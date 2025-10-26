from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
import os
from dotenv import load_dotenv
from langgraph.prebuilt import create_react_agent

load_dotenv()

llm = ChatOpenAI(
    model=os.getenv("MODEL_NAME"),
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url=os.getenv("BASE_URL")
)

@tool
def get_weather(city: str) -> str:
    """根据城市名称返回模拟天气情况（若未知城市返回提示）。"""
    dummy_weather = {
        "北京": "晴，28°C",
        "上海": "多云，22°C",
        "广州": "小雨，19°C"
    }
    return dummy_weather.get(city, "未找到天气信息")


@tool
def dress_advice(weather: str) -> str:
    """根据天气情况给出穿衣建议"""
    if "雨" in weather:
        return "记得带伞，穿防水外套。"
    if "多云" in weather:
        return "适合春秋装，薄外套即可。"
    if "晴" in weather:
        return "建议穿短袖，注意防晒。"
    return "根据体感增减衣物。"


tools = [get_weather, dress_advice]

# ========== 创建 ReAct Agent ==========
agent = create_react_agent(
    model=llm,
    tools=tools,
    # 你也可以自定义 system 提示词，引导先查天气再给建议
    prompt=(
        "你是一个勤于思考且会使用工具的助手。\n"
        "当用户询问与穿衣/天气相关的问题时：\n"
        "1) 若未明确天气，请先调用 get_weather(city) 获取天气；\n"
        "2) 拿到天气后，调用 dress_advice(weather) 给出建议；\n"
        "3) 最终回答时简洁明了，并在一段话里给出城市天气摘要 + 穿衣建议。"
    ),
)


def run_react_query(query: str):
    """
    :param query：用户输入给智能体的输入
    :return: 智能体的反馈
    """
    content = ""
    for step in agent.stream({"messages": [{"role": "user", "content": query}]}, stream_mode="values"):
        # 打印msg的信息
        msg = step["messages"]["content"]
        # 获取角色信息
        role = msg.type
        # 获取内容信息
        content = msg.content
        # 打印角色和内容
        print(f"{role}: {content}")
    return content


def main():
    print("🤖 ReAct 天气助手（输入 exit 退出）")
    print("示例：'我在上海要穿什么？' 或 '北京天气怎样，穿啥？'\n")
    while True:
        user_input = input("你：").strip()
        if user_input.lower() == "exit":
            print("👋 再见！")
            break
        run_react_query(user_input)


if __name__ == "__main__":
    main()