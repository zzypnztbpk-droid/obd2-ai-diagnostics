#!/usr/bin/env python3
"""
OBD2 AI Diagnostics — расширенный прототип.
Автоопределение машины по VIN, полный сбор DTC, анализ через Grok.
"""

import argparse
import os
import json
from typing import Optional, Tuple, List, Dict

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
    "P0420": "Эффективность катализатора ниже порога (Bank 1).",
    "P0171": "Слишком бедная смесь (Bank 1).",
    "P0300": "Случайные/множественные пропуски зажигания.",
    "P0128": "Температура ОЖ ниже термостата.",
    "P0442": "Малая утечка EVAP.",
}


def get_ai_client() -> Optional[OpenAI]:
    key = os.getenv("XAI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not key:
        console.print("[yellow]Нет API-ключа. Офлайн-режим.[/yellow]")
        return None
    base = "https://api.x.ai/v1" if os.getenv("XAI_API_KEY") else None
    return OpenAI(api_key=key, base_url=base) if base else OpenAI(api_key=key)


def identify_vehicle_from_vin(vin: str, client: Optional[OpenAI]) -> str:
    if not vin or vin == "недоступен":
        return "не определён"
    if not client:
        return f"VIN: {vin[:8]}... (расшифровка требует API)"
    try:
        resp = client.chat.completions.create(
            model="grok-4-1-fast-reasoning",
            messages=[{
                "role": "user",
                "content": f"Расшифруй VIN {vin}. Дай кратко: марка, модель, год, двигатель (если известно). Одной строкой."
            }],
            temperature=0.1,
            max_tokens=100,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        return f"VIN: {vin}"


def analyze_with_ai(client: OpenAI, vehicle: str, vin: str, dtcs: list, live: dict, supported_count: int) -> str:
    prompt = f"""Ты — опытный автомеханик-диагност. Анализируй полные данные OBD2.

Автомобиль: {vehicle}
VIN: {vin}
Поддерживаемых PID: {supported_count}
Коды ошибок (DTC): {', '.join(dtcs) if dtcs else 'нет'}
Live-данные: {json.dumps(live, ensure_ascii=False)}

Дай:
1. Краткое резюме состояния
2. Серьёзность
3. Вероятные причины
4. Конкретные шаги проверки и безопасные действия (чтение, сброс кодов, адаптация где возможно)
5. Что нельзя сделать через стандартный OBD2 (глубокая кодировка/тюнинг требует заводские протоколы)

Отвечай по-русски, спокойно, по делу. Предупреждай о рисках любых записей в ECU."""

    try:
        resp = client.chat.completions.create(
            model="grok-4-1-fast-reasoning",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1000,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"Ошибка ИИ: {e}"


def read_obd(demo: bool = False) -> Tuple[str, str, List[str], Dict, int]:
    if demo or obd is None:
        return "демо", "DEMO1234567890123", ["P0420", "P0171"], {
            "RPM": 850, "Speed": 0, "Coolant Temp": 92, "MAF": 4.2,
            "STFT B1": 12.5, "LTFT B1": 8.0
        }, 42

    connection = obd.OBD()
    if not connection.is_connected():
        console.print("[red]Не удалось подключиться к адаптеру.[/red]")
        return "ошибка", "", [], {}, 0

    # VIN
    vin = "недоступен"
    try:
        if obd.commands.VIN in connection.supported_commands:
            resp = connection.query(obd.commands.VIN)
            if not resp.is_null() and resp.value:
                vin = str(resp.value).strip()
    except Exception:
        pass

    # Все DTC
    dtcs = []
    for cmd_name in ["GET_DTC", "GET_CURRENT_DTC"]:
        try:
            cmd = getattr(obd.commands, cmd_name, None)
            if cmd and cmd in connection.supported_commands:
                resp = connection.query(cmd)
                if resp.value:
                    dtcs.extend([str(c[0]) for c in resp.value if c])
        except Exception:
            pass

    # Live-данные (только поддерживаемые)
    live = {}
    important = ["RPM", "SPEED", "COOLANT_TEMP", "MAF", "THROTTLE_POS",
                 "FUEL_LEVEL", "ENGINE_LOAD", "INTAKE_TEMP", "SHORT_FUEL_TRIM_1",
                 "LONG_FUEL_TRIM_1", "O2_B1S1", "TIMING_ADVANCE"]
    for name in important:
        try:
            cmd = getattr(obd.commands, name, None)
            if cmd and cmd in connection.supported_commands:
                resp = connection.query(cmd)
                if not resp.is_null():
                    live[name] = str(resp.value)
        except Exception:
            pass

    supported_count = len(connection.supported_commands)
    connection.close()
    return vin, vin, list(set(dtcs)), live, supported_count


def main():
    parser = argparse.ArgumentParser(description="OBD2 AI Diagnostics")
    parser.add_argument("--demo", action="store_true", help="Демо-режим")
    args = parser.parse_args()

    console.print(Panel("[bold]OBD2 AI Diagnostics[/bold]\nАвтоопределение + полный скан...", title="Статус"))

    vin_raw, vin, dtcs, live, supp = read_obd(args.demo)

    client = get_ai_client()
    vehicle = identify_vehicle_from_vin(vin if vin != "недоступен" else "", client)

    table = Table(title="Результат скана")
    table.add_column("Параметр")
    table.add_column("Значение")
    table.add_row("VIN", vin or "—")
    table.add_row("Автомобиль", vehicle)
    table.add_row("Поддерживаемых PID", str(supp))
    table.add_row("DTC", ", ".join(dtcs) or "нет")
    for k, v in live.items():
        table.add_row(k, str(v))
    console.print(table)

    if client and (dtcs or live):
        console.print("\n[cyan]Анализ ИИ...[/cyan]")
        analysis = analyze_with_ai(client, vehicle, vin, dtcs, live, supp)
        console.print(Panel(analysis, title="Заключение ИИ", border_style="green"))
    else:
        console.print("\n[yellow]Офлайн-подсказки:[/yellow]")
        for code in dtcs:
            console.print(f"• {code}: {OFFLINE_DTC.get(code, 'Нет описания')}")

    console.print("\n[dim]Готово, сэр. Глубокая кодировка требует заводских протоколов.[/dim]")


if __name__ == "__main__":
    main()
