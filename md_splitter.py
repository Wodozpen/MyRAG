import re
import os
import sys
import json
import logging
from typing import List, Tuple

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("md_splitter")

# ==================== 文档处理配置 ====================
max_content_length = 2000   # 切片最大长度
min_content_length = 500    # 合并短内容的最小长度
overlap_sentences = 1       # 句子级切分时的重叠句数

# ---------- 递归字符切分器：优先 langchain，缺失则内置等价回退 ----------
try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    logger.info("使用 langchain_text_splitters.RecursiveCharacterTextSplitter")
except Exception:
    logger.info("未检测到 langchain，启用内置 RecursiveCharacterTextSplitter 回退实现")

    class RecursiveCharacterTextSplitter:
        """与 langchain 同名同参的轻量等价实现：按 separators 优先级递归切分。"""
        def __init__(self, chunk_size=1000, chunk_overlap=0, separators=None, **kw):
            self.chunk_size = chunk_size
            self.chunk_overlap = chunk_overlap
            self.separators = separators or ["\n\n", "\n", " ", ""]

        def split_text(self, text):
            return self._split(text, self.separators)

        def _split(self, text, seps):
            if len(text) <= self.chunk_size:
                return [text] if text.strip() else []
            sep = seps[0] if seps else ""
            remaining = seps[1:] if seps else []
            if sep == "":
                out, step = [], max(1, self.chunk_size - self.chunk_overlap)
                for i in range(0, len(text), step):
                    out.append(text[i:i + self.chunk_size])
                return [o for o in out if o.strip()]
            pieces = text.split(sep)
            merged, buf = [], ""
            for p in pieces:
                cand = (buf + sep + p) if buf else p
                if len(cand) <= self.chunk_size:
                    buf = cand
                elif len(p) <= self.chunk_size:
                    merged.append(buf)
                    buf = p
                else:
                    if buf:
                        merged.append(buf)
                    if remaining:
                        merged.extend(self._split(p, remaining))
                    else:
                        step = max(1, self.chunk_size - self.chunk_overlap)
                        merged.extend([p[i:i + self.chunk_size]
                                       for i in range(0, len(p), step)])
                    buf = ""
            if buf:
                merged.append(buf)
            return [m for m in merged if m.strip()]


class DocumentSplitError(Exception):
    """文档切分异常。"""


def _is_html_table_block(text):
    """判断文本块是否为 HTML 表格。"""
    low = text.lower()
    return "<table" in low and "</table>" in low


# ---------------- Step 1: 获取输入 ----------------
def _get_inputs(state):
    logger.info("step_1：获取输入")
    content = state.get("md_content", "")
    if not content.strip():
        raise DocumentSplitError("md_content 为空，无法切分")
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    file_title = state.get("file_title", "")
    return content, file_title, max_content_length


# ---------------- Step 2: 按标题一级切分（带层级追踪） ----------------
def _split_by_headings(content, file_title):
    """按 Markdown 标题行切分，向上追踪层级找 parent_title；代码围栏内的 # 不误识别。"""
    logger.info("step_2：按标题切分并追踪层级")
    heading_re = re.compile(r"^\s*(#{1,6})\s+(.+)")
    lines = content.split("\n")
    sections = []
    current_title = ""
    current_level = 0
    body_lines = []
    has_title = False
    in_fence = False
    hierarchy = [""] * 7   # 记录 1-6 级标题的最新足迹

    def _flush():
        body = "\n".join(body_lines).strip()
        if current_title or body:
            parent_title = next(
                (hierarchy[lvl] for lvl in range(current_level - 1, 0, -1) if hierarchy[lvl]),
                current_title or file_title,
            )
            sections.append({
                "title": current_title,
                "body": body,
                "file_title": file_title,
                "parent_title": parent_title,
                "level": current_level,
            })

    for line in lines:
        if line.strip().startswith("```") or line.strip().startswith("~~~"):
            in_fence = not in_fence
        match = heading_re.match(line) if not in_fence else None
        if match:
            has_title = True
            _flush()
            level = len(match.group(1))
            current_level = level
            current_title = line.strip()
            hierarchy[level] = current_title
            for i in range(level + 1, 7):   # 清除子标题足迹
                hierarchy[i] = ""
            body_lines = []
        else:
            body_lines.append(line)
    _flush()
    return sections, has_title


# ---------------- Step 4: 二次切分 + 合并短章节 ----------------
def _split_and_merge(sections, max_length, min_length):
    logger.info("step_4：二次切分和合并")
    if max_length <= 0:
        return sections
    split_result = []
    for section in sections:
        split_result.extend(_split_long_section(section, max_length))
    return _merge_short_sections(split_result, min_length)


def _split_long_section(section, max_length):
    """切分超长章节；遇到 HTML 表格直接独立成块（表格原子性）。"""
    title = section.get("title", "")
    body = section.get("body", "")
    file_title = section.get("file_title", "")
    parent_title = section.get("parent_title", title)

    if len(body) + len(title) <= max_length:
        return [section]

    pattern = re.compile(r"(<table.*?</table>)", re.DOTALL | re.IGNORECASE)
    parts = pattern.split(body)

    if len(parts) <= 1:   # 无表格 -- 纯文本递归切分
        return _split_text_block(body, title, file_title, parent_title, max_length)

    chunks = []
    part_num = 0
    for part in parts:
        if not part.strip():
            continue
        part_num += 1
        if _is_html_table_block(part):
            # 优化 a：表格独立成块
            chunks.append({
                "title": ("%s-table" % title) if title else "table",
                "body": part.strip(),
                "file_title": file_title,
                "parent_title": parent_title,
                "part": part_num,
                "has_table": True,
            })
        else:
            text_chunks = _split_text_block(
                part.strip(), title, file_title, parent_title, max_length, part_num - 1
            )
            chunks.extend(text_chunks)
            part_num += len(text_chunks) - 1

    for i, chunk in enumerate(chunks):
        chunk["part"] = i + 1
    return chunks if chunks else [section]


def _split_text_block(text, title, file_title, parent_title, max_length, start_part=0):
    """微观切分：超长纯文本块用递归字符切分器切碎。"""
    title_prefix = ("%s\n\n" % title) if title else ""
    available = max_length - len(title_prefix)

    if len(text) <= available or available <= 0:
        return [{
            "title": title if title else "chunk-1",
            "body": text,
            "file_title": file_title,
            "parent_title": parent_title,
            "part": start_part + 1,
            "has_table": False,
        }]

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=available,
        chunk_overlap=0,
        separators=["\n\n", "\n", "。", "！", "？", "；", ".", "!", "?", ";", " "],
    )
    pieces = splitter.split_text(text)

    chunks = []
    for i, piece in enumerate(pieces):
        chunks.append({
            "title": ("%s-%d" % (title, i + 1)) if title else ("chunk-%d" % (start_part + i + 1)),
            "body": piece.strip(),
            "file_title": file_title,
            "parent_title": parent_title,
            "part": start_part + i + 1,
            "has_table": False,
        })
    return chunks


def _should_merge(current, next_sec, min_length):
    """优化 b 判定：含表格不合并；不同父标题不合并；当前块够长不合并。"""
    if current.get("has_table") or next_sec.get("has_table"):
        return False
    if current.get("parent_title") != next_sec.get("parent_title"):
        return False
    if len(current.get("body", "")) >= min_length:
        return False
    return True


def _merge_short_sections(sections, min_length):
    """优化版合并：先并入表格前缀短文本，再常规合并同父标题的短块。"""
    if not sections:
        return []

    # 第一步：表格前面的短文本优先与表格合并（短文本是表格的语义前缀）
    merged_with_tables = []
    i = 0
    while i < len(sections):
        current = sections[i]
        if (i + 1 < len(sections)
                and sections[i + 1].get("has_table")
                and not current.get("has_table")
                and len(current.get("body", "")) < min_length):
            table_sec = sections[i + 1]
            table_sec["body"] = ("%s\n\n%s" % (current["body"], table_sec["body"])).strip()
            if current.get("title") and not current["title"].endswith("-table"):
                table_sec["title"] = current["title"]
            merged_with_tables.append(table_sec)
            i += 2
            continue
        merged_with_tables.append(current)
        i += 1

    # 第二步：常规合并文本块
    merged = []
    current = merged_with_tables[0]
    for next_sec in merged_with_tables[1:]:
        if _should_merge(current, next_sec, min_length):
            current["body"] = ("%s\n\n%s" % (current["body"], next_sec["body"])).strip()
            if next_sec.get("title") and "#" not in next_sec["title"]:
                current["title"] = next_sec["title"]
        else:
            merged.append(current)
            current = next_sec
    merged.append(current)
    return merged


# ---------------- Step 5: 组装最终 content ----------------
def _assemble_content(sections):
    logger.info("step_5：组装 content")
    result = []
    for sec in sections:
        title = sec.get("title", "")
        body = sec.get("body", "")
        content = ("%s\n\n%s" % (title, body)).strip() if title and body else (title or body)
        chunk = {"title": title, "content": content, "file_title": sec.get("file_title", "")}
        for k in ("parent_title", "part", "has_table"):   # 保留溯源信息
            if k in sec:
                chunk[k] = sec[k]
        result.append(chunk)
    return result


# ---------------- Step 6: 日志统计 ----------------
def _log_summary(raw_content, sections, max_length):
    logger.info("step_6：日志与输出统计")
    logger.info("原文档行数: %d" % (raw_content.count("\n") + 1))
    logger.info("最终切分章节数: %d" % len(sections))
    logger.info("最大切片长度: %d" % max_length)
    if sections:
        logger.info("章节预览:")
        for i, sec in enumerate(sections[:5]):
            logger.info("  %d. %s" % (i + 1, sec.get("title", "")[:50]))


# ---------------- Step 7: 备份切片 ----------------
def _backup_chunks(state, sections):
    logger.info("step_7：备份切片")
    local_dir = state.get("file_dir", state.get("local_dir", ""))
    if not local_dir:
        logger.debug("未设置 file_dir/local_dir，跳过备份")
        return
    try:
        os.makedirs(local_dir, exist_ok=True)
        output_path = os.path.join(local_dir, "chunks.json")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(sections, f, ensure_ascii=False, indent=2)
        logger.info("已备份到: %s" % output_path)
    except Exception as e:
        logger.warning("备份失败: %s" % e)


# ==================== 主流程 ====================
def process_markdown(state):
    """完整的 Markdown 文档处理流程。"""
    content, file_title, max_length = _get_inputs(state)
    sections, has_title = _split_by_headings(content, file_title)

    # Step 3: 全文无标题 -- 整体作为单个 chunk
    if not has_title:
        sections = [{
            "title": "无标题", "body": content,
            "file_title": file_title, "parent_title": file_title,
        }]
        logger.info("全文无标题，作为单个 chunk 处理")

    sections = _split_and_merge(sections, max_length, min_content_length)  # Step 4
    sections = _assemble_content(sections)                                   # Step 5
    _log_summary(content, sections, max_length)                              # Step 6
    state["chunks"] = sections
    _backup_chunks(state, sections)                                          # Step 7
    return state


if __name__ == "__main__":
    sample = sys.argv[1] if len(sys.argv) > 1 else "sample.md"
    with open(sample, "r", encoding="utf-8") as f:
        content = f.read().strip()
    state = {
        "file_title": os.path.splitext(os.path.basename(sample))[0],
        "md_content": content,
        "file_dir": os.path.dirname(os.path.abspath(sample)),
    }
    state = process_markdown(state)
    print("\n" + "=" * 50)
    print("切片执行完毕，切片结果概览：")
    print("=" * 50)
    for idx, c in enumerate(state.get("chunks", []), 1):
        flag = " [表格块]" if c.get("has_table") else ""
        print("\n切片 %d%s  (长度 %d 字符)" % (idx, flag, len(c["content"])))
        print("-" * 44)
        print(c["content"][:300] + ("..." if len(c["content"]) > 300 else ""))
