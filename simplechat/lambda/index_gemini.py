# 発展1: Bedrock の代わりに Gemini API を呼ぶ版
# 本番ファイルは index.py。このファイルは参照用。
# 使い方: index.py をこの内容に書き換えてデプロイする。
#
# 変更点まとめ:
#   - invoke_bedrock() を invoke_gemini() に置き換え
#   - 認証: IAM ロールではなく Secrets Manager から API キーを取得
#   - メッセージ形式: "content":[{"text":...}] → "parts":[{"text":...}], role "assistant" → "model"
#   - 生成設定: inferenceConfig → generationConfig, maxTokens → maxOutputTokens
#   - レスポンス解析: output.message.content[0].text → candidates[0].content.parts[0].text
import json
import os
import boto3
import urllib.request
import urllib.error
from datetime import datetime, timezone


MODEL_ID = os.environ.get("MODEL_ID", "gemini-3.5-flash-lite")
GEMINI_SECRET_ARN = os.environ.get("GEMINI_SECRET_ARN", "")
MAX_MESSAGE_CHARS = 4000
MAX_HISTORY_MESSAGES = 20

RESPONSE_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token",
    "Access-Control-Allow-Methods": "OPTIONS,POST"
}

# API キーはグローバルにキャッシュ（Lambda の再起動まで再利用）
_gemini_api_key = None


def get_gemini_api_key():
    global _gemini_api_key
    if _gemini_api_key is None:
        client = boto3.client("secretsmanager", region_name=os.environ.get("AWS_REGION", "us-east-1"))
        _gemini_api_key = client.get_secret_value(SecretId=GEMINI_SECRET_ARN)["SecretString"]
        print("Loaded Gemini API key from Secrets Manager")
    return _gemini_api_key


class BadRequest(Exception):
    pass


def make_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": RESPONSE_HEADERS,
        "body": json.dumps(body)
    }


def parse_request(event):
    try:
        body = json.loads(event.get('body') or '')
    except json.JSONDecodeError:
        raise BadRequest("request body must be JSON")
    if not isinstance(body, dict):
        raise BadRequest("request body must be a JSON object")

    message = body.get('message')
    if not isinstance(message, str) or not message.strip():
        raise BadRequest("message must be a non-empty string")
    if len(message) > MAX_MESSAGE_CHARS:
        raise BadRequest(f"message must be at most {MAX_MESSAGE_CHARS} characters")

    conversation_history = body.get('conversationHistory', [])
    if not isinstance(conversation_history, list):
        raise BadRequest("conversationHistory must be a list")

    history = conversation_history[-MAX_HISTORY_MESSAGES:]
    while history and history[0]["role"] != "user":
        history = history[1:]

    return message, history


def invoke_gemini(messages, api_key):
    """Gemini API generateContent を呼ぶ。
    messages: [{"role": "user"|"assistant", "content": str}, ...]
    Bedrock との違い:
      - role "assistant" → "model"
      - content str → parts: [{"text": str}]
      - inferenceConfig → generationConfig, maxTokens → maxOutputTokens
      - 認証: x-goog-api-key ヘッダー
    """
    contents = []
    for msg in messages:
        role = "model" if msg["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    payload = {
        "contents": contents,
        "generationConfig": {
            "maxOutputTokens": 512,
            "temperature": 0.7,
            "topP": 0.9,
        }
    }

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_ID}:generateContent"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def lambda_handler(event, context):
    try:
        message, conversation_history = parse_request(event)
        print("Processing message:", message)
        print("Using model:", MODEL_ID, "(Gemini API)")

        messages = conversation_history.copy()
        messages.append({"role": "user", "content": message})

        api_key = get_gemini_api_key()
        response_body = invoke_gemini(messages, api_key)
        print("Gemini response:", json.dumps(response_body, ensure_ascii=False))

        assistant_response = response_body["candidates"][0]["content"]["parts"][0]["text"]
        messages.append({"role": "assistant", "content": assistant_response})

        return make_response(200, {
            "success": True,
            "response": assistant_response,
            "conversationHistory": messages
        })

    except BadRequest as error:
        print("Bad request:", str(error))
        return make_response(400, {"success": False, "error": str(error)})
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        print("Gemini API HTTP error:", error.code, body)
        return make_response(500, {"success": False, "error": "Internal server error"})
    except Exception as error:
        print("Error:", str(error))
        return make_response(500, {"success": False, "error": "Internal server error"})
