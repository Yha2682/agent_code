from os import getenv

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import AgentExecutor, tool, create_tool_calling_agent
from langchain_openai import ChatOpenAI

load_dotenv()

llm = ChatOpenAI(
    model=getenv("MODEL_NAME"),
    api_key=getenv("DASHSCOPE_API_KEY"),
    base_url=getenv("BASE_URL")

)


# 先写两个方法
@tool
def get_weather(city: str) -> str:
    """获取指定城市的天气信息"""
    city_weather_dict = {
        "北京": "晴",
        "上海": "阴",
        "广州": "雨",
        "深圳": "雪",
        "杭州": "雷阵雨"
    }

    return city_weather_dict.get(city, "未找到天气信息")


@tool
def get_dress_advice(weather: str) -> str:
    """根据天气给出穿衣建议"""
    weather_dress_advice_dict = {
        "晴": "穿T恤，注意防晒",
        "阴": "穿外套",
        "雨": "穿雨衣，带雨伞",
        "雪": "穿羽绒服",
        "雷阵雨": "注意防雷，不要在树下逗留"
    }
    return weather_dress_advice_dict.get(weather, "未找到穿衣建议")


# 创建工具调用代理
tools = [get_weather, get_dress_advice]

# 创建提示词
prompt = ChatPromptTemplate.from_messages(
    [
        ("system", "你一个智能助手，根据用户需求调用工具完成任务"),
        ("human", "{input}"),
        ("placeholder", "{agent_scratchpad}")
    ]
)

agent = create_tool_calling_agent(llm, tools, prompt)
# verbose=True: 打印代理执行过程,输出详细的日志信息
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

print("请跟大模型进行聊天吧！")
while True:
    user_input = input()
    if user_input == "q":
        break
    response = agent_executor.invoke({"input": user_input})
    print(response['output'])
