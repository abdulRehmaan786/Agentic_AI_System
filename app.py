import os
import pymysql
from flask import Flask, request, render_template
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

app = Flask(__name__)

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

# Database Connection
def get_db():
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        ssl_ca=os.environ["DB_SSL_CA"],
        ssl_verify_cert=True,
        ssl_verify_identity=True
    )


# Tool 1: Calculator
def calculator(a: float, b: float, operation: str) -> str:
    """Perform addition, subtraction, multiplication or division."""

    if operation == "add":
        return str(a + b)

    elif operation == "subtract":
        return str(a - b)

    elif operation == "multiply":
        return str(a * b)

    elif operation == "divide":
        if b == 0:
            return "Cannot divide by zero"
        return str(a / b)

    return "Invalid operation"


# Tool 2: Text Analysis
def text_analysis(text: str) -> str:
    """Count words and characters in the supplied text."""

    words = len(text.split())
    characters = len(text)

    return f"Words: {words}, Characters: {characters}"


# Save History
def save_history(user_request, tool_used, result):

    connection = get_db()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """INSERT INTO agent_history
                (user_request, tool_used, result)
                VALUES (%s, %s, %s)""",
                (user_request, tool_used, result)
            )

        connection.commit()

    finally:
        connection.close()


# Agentic AI
def run_agent(prompt):

    used_tools = []

    def calculator_tool(
        a: float, b: float, operation: str
    ) -> str:
        """Calculate using add, subtract, multiply or divide."""
        used_tools.append("Calculator")
        return calculator(a, b, operation)

    def text_analysis_tool(text: str) -> str:
        """Count words and characters in text."""
        used_tools.append("Text Analysis")
        return text_analysis(text)

    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are an AI assistant. Use the available "
                "tools for calculations and text analysis. "
                "Provide clear and accurate answers."
            ),
            tools=[calculator_tool, text_analysis_tool]
        )
    )

    result = response.text or "No response received"
    tool = ", ".join(used_tools) or "Gemini AI"

    save_history(prompt, tool, result)

    return result, tool


# Website
@app.route("/", methods=["GET", "POST"])
def home():

    result = ""
    tool = ""

    if request.method == "POST":

        prompt = request.form.get("prompt", "").strip()

        if prompt:
            try:
                result, tool = run_agent(prompt)
            except Exception:
                app.logger.exception("Agent request failed")
                result = "Request failed. Check server logs."

    return render_template(
        "index.html",
        result=result,
        tool=tool
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
