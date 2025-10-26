import json
import os
import re
from typing import List, Dict, Tuple, Optional
from langchain.agents import create_tool_calling_agent, AgentExecutor, tool
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from mysql.connector.pooling import MySQLConnectionPool
from dotenv import load_dotenv

load_dotenv()
DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DB", ""),
}
POOL_NAME = "LOCAL_MYSQL_POOL"
POOL_SIZE = 5
# 创建连接池 参数1: pool_name, 池名称, 参数2: pool_size, 池大小, 参数3: **DB_CONFIG, 数据库配置
pool = MySQLConnectionPool(pool_name=POOL_NAME, pool_size=POOL_SIZE, **DB_CONFIG)

llm = ChatOpenAI(
    model=os.getenv("MODEL_NAME"),
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url=os.getenv("BASE_URL")
)


# ========= 实用函数 =========
def select_only(sql: str) -> bool:
    """判断是否为单条 SELECT 查询，禁止写操作与多语句。"""
    # 去注释/空白
    cleaned = re.sub(r"/\*.*?\*/", "", sql, flags=re.S)
    cleaned = re.sub(r"--.*?$", "", cleaned, flags=re.M).strip()
    # 禁止多语句
    if ";" in cleaned.strip(";"):
        return False
    # 必须以 SELECT 开头
    return re.match(r"^\s*select\b", cleaned, flags=re.I) is not None


def fetchall_dict(cursor) -> List[Dict]:
    cols = [d[0] for d in cursor.description]
    return [dict(zip(cols, row)) for row in cursor.fetchall()]


def get_conn():
    return pool.get_connection()


# ========= 工具1：获取/刷新数据库结构 =========
SCHEMA_CACHE: Dict[str, Dict[str, List[Tuple[str, str, str]]]] = {}  # {db: {table: [(col, type, extra), ...]}}


def load_schema(database: Optional[str] = None) -> Dict[str, List[Tuple[str, str, str]]]:
    db = database or DB_CONFIG["database"]
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("""
                    SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_KEY, EXTRA
                    FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA = %s
                    ORDER BY TABLE_NAME, ORDINAL_POSITION
                    """, (db,))
        rows = cur.fetchall()

    schema: Dict[str, List[Tuple[str, str, str]]] = {}
    for table, col, coltype, is_nullable, key, extra in rows:
        schema.setdefault(table, []).append(
            (col, f"{coltype}{' NOT NULL' if is_nullable == 'NO' else ''}{' PK' if key == 'PRI' else ''}", extra or "")
        )
    SCHEMA_CACHE[db] = schema
    return schema


def schema_to_markdown(schema: Dict[str, List[Tuple[str, str, str]]]) -> str:
    lines = []
    for table, cols in schema.items():
        lines.append(f"## {table}")
        for c, t, e in cols:
            lines.append(f"- {c}: {t}{(' ' + e) if e else ''}")
    return "\n".join(lines)


@tool
def get_mysql_schema(db_name: Optional[str] = None) -> str:
    """获取（并缓存）指定数据库的结构，总结成可读文本。"""
    schema = load_schema(db_name)
    return schema_to_markdown(schema)


# ========= 工具2：执行只读查询 =========
@tool
def run_mysql_select(sql: str, limit: int = 100) -> str:
    """执行只读 SQL（仅允许 SELECT，限制返回行数，默认 100），返回 JSON。"""
    if not select_only(sql):
        return "安全限制：仅允许单条 SELECT 查询，且不允许多语句/写操作。"
    # 附加 LIMIT（如果用户没写）
    sql_to_run = sql
    if re.search(r"\blimit\b", sql, flags=re.I) is None:
        sql_to_run = f"{sql.strip()} LIMIT {limit}"

    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(sql_to_run)
            data = fetchall_dict(cur)
            return json.dumps({
                "rows": data,
                "row_count": len(data),
                "note": "仅展示最多前 {} 行。".format(limit)
            }, ensure_ascii=False)
    except Exception as e:
        return f"查询执行出错：{e}"


# ========= 工具3：按表名快速查看示例数据 =========
@tool
def peek_table(table: str, n: int = 10) -> str:
    """快速查看某张表的前 n 行，帮助用户熟悉数据。"""
    sql = f"SELECT * FROM `{table}` LIMIT {n}"
    return run_mysql_select(sql)


# ========= Prompt & Agent =========
SYSTEM_PROMPT = """你是一个资深 SQL 助手。
- 你拥有工具：get_mysql_schema（获取/刷新结构）、run_mysql_select（执行只读查询）、peek_table（查看样例）。
- 在生成查询前，若对字段不确定，请先调用 get_mysql_schema 明确表和字段，再产出 **标准 MySQL** 语句。
- 语句必须是单条 SELECT，不要包含 DROP/UPDATE/DELETE/INSERT/REPLACE/ALTER/CREATE 等写操作。
- 语句中字段名、表名尽量带反引号以避免保留字冲突；给出必要的 WHERE 限制与 LIMIT。
- 产出 SQL 后，请调用 run_mysql_select 执行并返回结果摘要；如结果为空，给出改进建议。
- 用户中文提问时用中文回答，英文就用英文。
"""

prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "{input}"),
    ("placeholder", "{agent_scratchpad}"),
])

tools = [get_mysql_schema, run_mysql_select, peek_table]
agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

# ========= 启动前预热（可选）=========
# 预加载一次 schema，减少首轮延迟
try:
    load_schema()
except Exception as e:
    print("预加载 schema 失败，不影响运行：", e)

# ========= 交互循环 =========
if __name__ == "__main__":
    print("✅ 已连接本地 MySQL。输入自然语言需求（输入 exit 退出）：")
    print("示例：'查一下最近 7 天每天订单数' 或 'users 表里按城市分组计数'")
    while True:
        user_input = input("> ").strip()
        if user_input.lower() in {"exit", "quit"}:
            break
        try:
            resp = agent_executor.invoke({"input": user_input})
            print("\n=== 输出 ===")
            print(resp["output"])
            print("============\n")
        except KeyboardInterrupt:
            break
        except Exception as e:
            print("错误：", e)
