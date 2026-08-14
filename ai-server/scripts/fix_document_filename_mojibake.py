"""修复知识库文档乱码文件名（历史数据修复脚本，幂等）。

背景：Node 网关 multer/busboy 曾按 latin1 解码 multipart 文件名，导致中文文件名
被解析成乱码入库（如 è¿3å¹´ææææ±æ»æ¥å.md，原始应为「近3年新手机汇总报告.md」）。

恢复方式：乱码字符串本身就是原始 UTF-8 字节的 latin1 解码结果，
将其按 latin1 重新编码还原字节，再按 utf8 解码即得原始文件名。

安全策略（不误伤正常数据）：
    - 正常中文文件名 encode('latin1') 会抛 UnicodeEncodeError → 跳过
    - 纯 ASCII 文件名恢复后与原值一致 → 跳过
    - 恢复结果包含控制字符视为无效 → 跳过

用法：python scripts/fix_document_filename_mojibake.py
"""
import pymysql

# 连接信息与 Python 服务配置一致（见 ai-server/.env 或 app/core/config.py）
DB = dict(host="localhost", port=3306, user="root", password="123456", db="ai_kb_server", charset="utf8mb4")


def fix_name(name: str) -> str | None:
    """尝试把 latin1 乱码文件名恢复为 UTF-8 原文；无法安全恢复时返回 None。"""
    try:
        fixed = name.encode("latin1").decode("utf8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return None
    # 含控制字符说明解码结果不可信，放弃修复
    if fixed != name and not any(ord(ch) < 0x20 for ch in fixed):
        return fixed
    return None


def main() -> None:
    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    cur.execute("SELECT id, file_name FROM ai_kb_document")
    rows = cur.fetchall()

    fixed_count = 0
    for doc_id, file_name in rows:
        fixed = fix_name(file_name)
        if fixed:
            cur.execute("UPDATE ai_kb_document SET file_name = %s WHERE id = %s", (fixed, doc_id))
            fixed_count += 1
            print(f"[修复] id={doc_id}  {file_name}  ->  {fixed}")

    conn.commit()
    conn.close()
    print(f"\n完成：共扫描 {len(rows)} 条文档记录，修复 {fixed_count} 条乱码文件名。")


if __name__ == "__main__":
    main()
