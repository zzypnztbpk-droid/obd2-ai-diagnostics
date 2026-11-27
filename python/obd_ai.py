#!/usr/bin/env python3
"""
OBD2 AI Diagnostics — прототип.
Чтение данных с ELM327 + анализ через Grok (xAI API).
"""

import argparse
import os
import json
from typing import Optional

try:
    import obd
except ImportError:
    obd = None

from openai import OpenAI
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

load_dotenv()
console = Console()

OFFLINE_DTC = {
    "P0420": "Эффективность катализатора ниже порога (Bank 1). Часто: катализатор, лямбда-зонды, утечки выхлопа.",
    "P0171": "Слишком бедная смесь (Bank 1). Возможны: подсос воздуха, MAF, топливный насос, форсунки.",
    "P0300": "Случайные/множественные пропуски зажигания. Свечи, катушки, топливо, компрессия.",
    "P0128": "Температура охлаждающей жидкости ниже термостата. Термостат, датчик ECT.",
    "P0442": "Малая утечка в системе EVAP. Крышка бака, шланги, клапан.",
}


def get_ai_client() -> Optional[OpenAI]:
    key = os.getenv("XAI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key:
        console.print("[yellow]Нет API-ключа. Работаем в офлайн-режиме.[/yellow]")
        return None
    base = "https://api.x.ai/v1" if os.getenv("XAI_API_KEY") else None
    return OpenAI(api_key=key, base_url=base) if base else OpenAI(api_key=key)


def analyze_with_ai(client: OpenAI, dtcs: list, live: dict, vehicle: str = "неизвестно") -> str:
    prompt = f"""Ты — опытный автомеханик. Анализируй данные OBD2.

Автомобиль: {vehicle}
Коды ошибок (DTC): {', '.join(dtcs) if dtcs else 'нет'}
Текущие параметры: {json.dumps(live, ensure_ascii=False)}

Дай:
1. Краткое резюме (1-2 предложения)
2. Серьёзность (низкая / средняя / высокая)
3. Наиболее вероятные причины (список)
4. Конкретные шаги проверки (нумерованный список)
5. Ориентировочная стоимость ремонта в тенге/рублях (если уместно)

Отвечай по-русски, спокойно и по делу."""

    try:
        resp = client.chat.completions.create(
            model="grok-4-1-fast-reasoning",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=800,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"Ошибка ИИ: {e}"


def read_obd(demo: bool = False) -> tuple[list, dict]:
    if demo or obd is None:
        return ["P0420", "P0171"], {
            "RPM": 850,
            "Speed": 0,
            "Coolant Temp": 92,
            "MAF": 4.2,
            "Short Term Fuel Trim B1": 12.5,
            "Long Term Fuel Trim B1": 8.0,
        }

    connection = obd.OBD()
    if not connection.is_connected():
        console.print("[red]Не удалось подключиться к адаптеру.[/red]")
        return [], {}

    dtcs = []
    for cmd in [obd.commands.GET_DTC, obd.commands.GET_CURRENT_DTC]:
        try:
            resp = connection.query(cmd)
            if resp.value:
                dtcs.extend([str(c[0]) for c in resp.value])
        except Exception:
            pass

    live = {}
    for name, cmd in [
        ("RPM", obd.commands.RPM),
        ("Speed", obd.commands.SPEED),
        ("Coolant Temp", obd.commands.COOLANT_TEMP),
        ("MAF", obd.commands.MAF),
        ("Throttle", obd.commands.THROTTLE_POS),
        ("Fuel Level", obd.commands.FUEL_LEVEL),
    ]:
        try:
            resp = connection.query(cmd)
            if not resp.is_null():
                live[name] = str(resp.value)
        except Exception:
            pass

    connection.close()
    return list(set(dtcs)), live


def main():
    parser = argparse.ArgumentParser(description="OBD2 AI Diagnostics")
    parser.add_argument("--demo", action="store_true", help="Демо-режим без машины")
    parser.add_argument("--vehicle", default="неизвестно", help="Марка/модель/год")
    args = parser.parse_args()

    console.print(Panel("[bold]OBD2 AI Diagnostics[/bold]\nПодключение и анализ...", title="Статус"))

    dtcs, live = read_obd(args.demo)

    table = Table(title="Данные")
    table.add_column("Параметр")
    table.add_column("Значение")
    for k, v in live.items():
        table.add_row(k, str(v))
    table.add_row("DTC", ", ".join(dtcs) or "нет")
    console.print(table)

    client = get_ai_client()
    if client and (dtcs or live):
        console.print("\n[cyan]Анализ ИИ...[/cyan]")
        analysis = analyze_with_ai(client, dtcs, live, args.vehicle)
        console.print(Panel(analysis, title="Заключение ИИ", border_style="green"))
    else:
        console.print("\n[yellow]Офлайн-подсказки:[/yellow]")
        for code in dtcs:
            console.print(f"• {code}: {OFFLINE_DTC.get(code, 'Нет описания в базе')}")

    console.print("\n[dim]Готово, сэр.[/dim]")


if __name__ == "__main__":
    main()
