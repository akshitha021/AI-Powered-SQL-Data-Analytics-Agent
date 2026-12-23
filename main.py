from google import genai
from dotenv import load_dotenv
import os
import json

from data_tools import (
    analyze_data,
    get_dataset_info,
    create_chart,
    query_data
)


# ==========================================
# 1. LOAD API KEY
# ==========================================

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY was not found in .env")

client = genai.Client(api_key=api_key)


# ==========================================
# 2. SELECT DATASET
# ==========================================

print("========================================")
print("       DATA ANALYST AI AGENT")
print("========================================")

file_path = input(
    "\nEnter your CSV/Excel file path: "
).strip()

if not os.path.exists(file_path):
    raise FileNotFoundError(
        f"File not found: {file_path}"
    )

print(f"\nUsing dataset: {file_path}")
print("Type 'exit' to stop.\n")


# ==========================================
# 3. ANALYZE DATA TOOL
# ==========================================

analyze_data_tool = {
    "type": "function",
    "name": "analyze_data",
    "description": (
        "Analyzes the dataset using Pandas. "
        "Use this tool when the user asks about "
        "revenue, sales, products, quantities, "
        "regions, averages, totals, or business insights."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "The user's data analysis question."
            }
        },
        "required": ["question"]
    }
}


# ==========================================
# 4. DATASET INFO TOOL
# ==========================================

dataset_info_tool = {
    "type": "function",
    "name": "get_dataset_info",
    "description": (
        "Returns dataset information including "
        "rows, columns, column names, data types, "
        "missing values, and sample rows."
    ),
    "parameters": {
        "type": "object",
        "properties": {}
    }
}


# ==========================================
# 5. CREATE CHART TOOL
# ==========================================

create_chart_tool = {
    "type": "function",
    "name": "create_chart",
    "description": (
        "Creates a chart from the dataset. "
        "Supported chart types are bar and pie. "
        "Supported categories are Product and Region. "
        "Supported values are Revenue and Quantity."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "chart_type": {
                "type": "string",
                "enum": ["bar", "pie"],
                "description": "Type of chart."
            },
            "category": {
                "type": "string",
                "enum": ["Product", "Region"],
                "description": "Category to group by."
            },
            "value": {
                "type": "string",
                "enum": ["Revenue", "Quantity"],
                "description": "Value to measure."
            }
        },
        "required": [
            "chart_type",
            "category",
            "value"
        ]
    }
}


# ==========================================
# 6. QUERY DATA TOOL
# ==========================================

query_data_tool = {
    "type": "function",
    "name": "query_data",
    "description": (
        "Performs calculations on dataset columns. "
        "Supported operations are sum, average, "
        "minimum, maximum, count, unique, group_sum, "
        "and group_average."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "enum": [
                    "sum",
                    "average",
                    "minimum",
                    "maximum",
                    "count",
                    "unique",
                    "group_sum",
                    "group_average"
                ]
            },
            "column": {
                "type": "string",
                "description": "Column to calculate."
            },
            "group_by": {
                "type": "string",
                "description": (
                    "Column used for grouping. "
                    "Required for group_sum and group_average."
                )
            }
        },
        "required": ["operation"]
    }
}


# ==========================================
# 7. AVAILABLE TOOLS
# ==========================================

tools = [
    analyze_data_tool,
    dataset_info_tool,
    create_chart_tool,
    query_data_tool
]


# ==========================================
# 8. AGENT LOOP
# ==========================================

while True:

    user_input = input("You: ")

    if user_input.lower() == "exit":
        print("\nAgent stopped.")
        break

    try:

        # ----------------------------------
        # Ask Gemini
        # ----------------------------------

        interaction = client.interactions.create(
            model="gemini-3.6-flash",
            input=user_input,
            tools=tools
        )

        function_called = False

        # ----------------------------------
        # Process tool calls
        # ----------------------------------

        for step in interaction.steps:

            if step.type != "function_call":
                continue

            function_called = True

            print(f"\nTool called: {step.name}")

            arguments = step.arguments


            # ==================================
            # ANALYZE DATA
            # ==================================

            if step.name == "analyze_data":

                result = analyze_data(
                    arguments["question"],
                    file_path
                )


            # ==================================
            # DATASET INFO
            # ==================================

            elif step.name == "get_dataset_info":

                result = get_dataset_info(
                    file_path
                )


            # ==================================
            # CREATE CHART
            # ==================================

            elif step.name == "create_chart":

                result = create_chart(
                    chart_type=arguments["chart_type"],
                    category=arguments["category"],
                    value=arguments["value"],
                    file_path=file_path
                )


            # ==================================
            # QUERY DATA
            # ==================================

            elif step.name == "query_data":

                result = query_data(
                    operation=arguments["operation"],
                    column=arguments.get("column"),
                    group_by=arguments.get("group_by"),
                    file_path=file_path
                )


            else:

                result = {
                    "success": False,
                    "message": f"Unknown tool: {step.name}"
                }


            # ----------------------------------
            # Send result back to Gemini
            # ----------------------------------

            final_interaction = client.interactions.create(
                model="gemini-3.6-flash",
                previous_interaction_id=interaction.id,
                input=[
                    {
                        "type": "function_result",
                        "name": step.name,
                        "call_id": step.id,
                        "result": [
                            {
                                "type": "text",
                                "text": json.dumps(
                                    result,
                                    default=str
                                )
                            }
                        ]
                    }
                ],
                tools=tools
            )


            # ----------------------------------
            # Display AI response
            # ----------------------------------

            print(
                "\nAI:",
                final_interaction.output_text
            )


        # ----------------------------------
        # No tool was required
        # ----------------------------------

        if not function_called:

            print(
                "\nAI:",
                interaction.output_text
            )

    except Exception as e:

        print("\nERROR:")
        print(e)

    print()