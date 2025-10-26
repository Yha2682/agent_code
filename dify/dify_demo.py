import requests
import json

url = "http://localhost/v1/chat-messages"
headers = {
    "Authorization": "Bearer app-0QY44xqub0IoO3p56NAGNu6X",  # 请替换为你的有效API密钥
    "Content-Type": "application/json",
}

def handle_streaming_response(query, user="weiyunfei", conversation_id="", inputs=None, response_mode="streaming"):
    """
    处理流式响应，手动传入query进行回答
    :param query: 问题内容
    :param user: 用户名
    :param conversation_id: 会话ID
    :param inputs: 额外输入（dict）
    :param response_mode: 响应模式
    :return: 完整消息内容
    """
    if inputs is None:
        inputs = {}

    data = {
        "inputs": inputs,
        "query": query,
        "response_mode": response_mode,
        "conversation_id": conversation_id,
        "user": user,
    }

    response = requests.post(url, headers=headers, data=json.dumps(data), stream=True)

    if response.status_code == 200:
        print("流式响应内容:")
        full_message = ""

        for line in response.iter_lines():
            if line:
                # 解码字节流
                line_str = line.decode("utf-8")

                # 跳过 "data: " 前缀（如果有的话）
                if line_str.startswith("data: "):
                    line_str = line_str[6:]

                # 跳过 "[DONE]" 标记
                if line_str.strip() == "[DONE]":
                    break

                try:
                    # 尝试解析JSON
                    json_data = json.loads(line_str)

                    # 提取消息内容（根据API响应格式调整）
                    if "answer" in json_data:
                        message_chunk = json_data["answer"]
                        # flush=True参数的作用是强制刷新输出缓冲区，确保内容立即显示在终端，而不是等到缓冲区满或程序结束时才输出
                        print(message_chunk, end="", flush=True)
                        full_message += message_chunk
                    elif "message" in json_data:
                        message_chunk = json_data["message"]
                        print(message_chunk, end="", flush=True)
                        full_message += message_chunk
                    elif "content" in json_data:
                        message_chunk = json_data["content"]
                        print(message_chunk, end="", flush=True)
                        full_message += message_chunk

                except json.JSONDecodeError:
                    # 如果不是JSON格式，直接打印
                    print(line_str, end="", flush=True)
                    full_message += line_str

        print("\n\n完整消息内容:")
        print(full_message)
        return full_message
    else:
        print(f"请求失败，状态码: {response.status_code}")
        print(f"错误信息: {response.text}")
        return None

if __name__ == "__main__":
    print("=== 处理流式响应 ===")
    user_query = input("请输入你的问题：")
    streaming_result = handle_streaming_response(user_query)