"""
需求：当用户向大模型提问时，大模型可以自动调用我本地的两个方法（一个获取指定城市的天气信息，另一个根据天气给出穿衣建议），并将这些工具的执行结果整合成最终的回答返回给用户。
"""
import json
from openai import OpenAI


# 先写两个方法
def get_weather(city):
    city_weather_dict = {
        "北京": "晴",
        "上海": "阴",
        "广州": "雨",
        "深圳": "雪",
        "杭州": "雷阵雨"
    }

    return city_weather_dict.get(city, "未找到天气信息")


def get_dress_advice(weather):
    weather_dress_advice_dict = {
        "晴": "穿T恤，注意防晒",
        "阴": "穿外套",
        "雨": "穿雨衣，带雨伞",
        "雪": "穿羽绒服",
        "雷阵雨": "注意防雷，不要在树下逗留"
    }
    return weather_dress_advice_dict.get(weather, "未找到穿衣建议")


# 定义工具
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取指定城市的天气信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名称, 例如：北京，上海，广州，深圳，杭州"}
                },
                "required": ["city"]
            }
        }
    }, {
        "type": "function",
        "function": {
            "name": "get_dress_advice",
            "description": "根据天气给出穿衣建议",
            "parameters": {
                "type": "object",
                "properties": {
                    "weather": {"type": "string", "description": "天气信息, 例如：晴，阴，雨，雪，雷阵雨"}
                },
                "required": ["weather"]
            }
        }
    }
]


def get_llm_response(text: str):
    # 定义提示词
    messages = [
        {
            "role": "system",
            "content": "你是一个智能助手，根据用户需求调用工具完成任务"
        },
        {
            "role": "user",
            "content": text
        }
    ]

    tool_map = {
        "get_weather": get_weather,
        "get_dress_advice": get_dress_advice
    }

    client = OpenAI(api_key="sk-3ba88c3ea80740d1b139e64a7506208e", base_url="https://api.deepseek.com")

    while True:
        # 向模型发起请求
        resp = client.chat.completions.create(model="deepseek-chat", messages=messages, tools=tools, tool_choice="auto")
        print(resp)

        msg = resp.choices[0].message
        if not msg.tool_calls:
            break

        for tool_call in msg.tool_calls:
            # 获取工具名称
            tool_name = tool_call.function.name
            # 获取工具的参数
            tool_args = json.loads(tool_call.function.arguments)
            print(tool_name)
            print(tool_args)
            # 调用工具执行方法
            result = tool_map[tool_name](**tool_args)
            print(result)
            # 将工具执行结果添加到消息列表中
            messages.append({"role": "assistant", "tool_calls": [tool_call]})
            messages.append({"role": "tool", "name": tool_name, "content": result, "tool_call_id": tool_call.id})
    return msg.content


print(get_llm_response("我明天要去深圳，该准备啥衣服呢？"))