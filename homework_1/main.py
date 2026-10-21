import os
import json
from openai import OpenAI
from dotenv import load_dotenv

# Načte proměnné z .env (OPENROUTER_API_KEY) do os.environ
load_dotenv()

# OpenRouter má API kompatibilní s OpenAI, takže stačí OpenAI klient s jinou base_url
client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.environ.get("OPENROUTER_API_KEY"),
)

MODEL = "minimax/minimax-m3.1-flash:free"
SYSTEM_PROMPT = "You are an AI assistant."

# Volitelné hlavičky, podle kterých OpenRouter řadí aplikace na openrouter.ai
EXTRA_HEADERS = {
    "HTTP-Referer": "https://github.com/lukaskellerstein/ai-agents-course",
    "X-Title": "AI Agents Course",
}


# Python funkce, kterou spustíme, když si o ni model řekne
def sum_tool(number1: int, number2: int):
    return {"sum": number1 + number2}


# Popis toolu pro model ve formátu OpenAI: název, k čemu slouží a jaké argumenty bere (JSON Schema).
# Model funkci sám nespouští – jen vrátí požadavek "zavolej sum_tool s těmito argumenty".
tools = [
    {
        "type": "function",
        "function": {
            "name": "sum_tool",
            "description": "Use this tool to get sum of two integers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "number1": {"type": "integer", "description": "First integer."},
                    "number2": {"type": "integer", "description": "Second integer."},
                },
                # Model musí vyplnit oba argumenty, jinak by funkce spadla
                "required": ["number1", "number2"],
            },
        },
    }
]

# Mapování názvu toolu (jak ho zná model) na skutečnou Python funkci
available_functions = {
    "sum_tool": sum_tool,
}


def call(prompt, history=None):
    # Bez předané historie začne nová konverzace (None místo [], aby se list nesdílel mezi voláními)
    if history is None:
        history = []

    # 1) Přidá zprávu uživatele do historie
    print(f"\n[USER] {prompt}")
    history.append({"role": "user", "content": prompt})

    # Smyčka běží, dokud model chce volat tooly (může jich být víc kol za sebou)
    while True:
        # 2) Pošle modelu system prompt + celou historii spolu s dostupnými tooly
        print(f"[API] Volám {MODEL} (zpráv v historii: {len(history)})")
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + history,
            tools=tools,
            max_tokens=2000,
            extra_headers=EXTRA_HEADERS,
        )
        message = response.choices[0].message

        # 3) Uloží odpověď modelu do historie celou (text, tool_calls i reasoning),
        #    exclude_none vynechá prázdná pole, která by API nemuselo přijmout;
        #    "role" jde napřed jen kvůli čitelnějšímu výpisu (SDK má content před role)
        history.append({"role": "assistant", **message.model_dump(exclude_none=True)})

        # 4) Model nechce žádný tool → je hotovo, vrátí finální odpověď
        if not message.tool_calls:
            print("[API] Model odpověděl bez toolu → hotovo")
            return response

        # 5) Model chce tool(y) → spustí každý požadovaný tool a výsledek přidá do historie
        print(f"[API] Model chce zavolat tooly: {len(message.tool_calls)}")
        for tool_call in message.tool_calls:
            print(f"[TOOL] Volám {tool_call.function.name} s argumenty {tool_call.function.arguments}")
            try:
                # Argumenty přichází jako JSON string, převede je na dict
                args = json.loads(tool_call.function.arguments)
                # Najde funkci podle názvu a zavolá ji s argumenty od modelu
                result = available_functions[tool_call.function.name](**args)
                content = json.dumps(result)
            except Exception as e:
                # Chybu nevyhodí, ale pošle ji modelu, ať na ni může reagovat
                content = f"Error: {e}"

            print(f"[TOOL] Výsledek: {content}")

            # 6) Výsledek toolu jde do historie jako zpráva s rolí "tool";
            #    tool_call_id páruje výsledek s konkrétním požadavkem modelu
            history.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": content,
            })

        # Smyčka pokračuje bodem 2) – model dostane výsledky toolů a odpoví


def main():
    # Sdílená historie – díky ní si model pamatuje předchozí zprávy
    history = []

    # První dotaz: model zavolá sum_tool a odpoví
    response = call("Kolik je 123 + 456?", history)
    print(f"[ASSISTANT] {response.choices[0].message.content}")

    # Druhý dotaz navazuje na první – model ví, o jaký výsledek jde, z historie
    response = call("A když k tomu přičteš 1000?", history)
    print(f"[ASSISTANT] {response.choices[0].message.content}")

    # Celá historie konverzace (user, assistant i tool zprávy)
    print("\n[HISTORY]")
    print(json.dumps(history, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
