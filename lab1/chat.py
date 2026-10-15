from openai import OpenAI
# from dataclasses import dataclass

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama"  # Required by SDK format; ignored by Ollama
)

def run_single_turn(history, question):

    messages = history + [{"role": "user", "content": question}]

    response = client.chat.completions.create(
        model="qwen2.5:1.5b",
        temperature=0.2,
        messages=messages
    )

    print("Model Output:\n")
    print(response.choices[0].message.content)

    return response.choices[0].message.content


# @dataclass
# class Messages:
#     user: str
#     assistant: str

if __name__ == "__main__":

    # run_single_turn()


    messages = []

    while(True):
        user_input = input("You: ")

        if user_input.lower() == "exit":
            break

        response = run_single_turn(messages, user_input)
        messages.append({
            "role": "user",
            "content": user_input
        })

        messages.append({
            "role": "assistant",
            "content": response
        })

        # print("You said:", user_input)