"""
Ultimate TTT – WebSocket Relay Server
Starten: python server.py
Für Render/Railway: PORT-Umgebungsvariable wird automatisch erkannt.
"""
import asyncio
import websockets
import json
import random
import string
import os

rooms = {}   # code -> [ws_X | None, ws_O | None]


def gen_code():
    while True:
        code = "".join(random.choices(string.ascii_uppercase, k=6))
        if code not in rooms:
            return code


async def handle(ws):
    room_code  = None
    player_idx = None

    try:
        raw = await asyncio.wait_for(ws.recv(), timeout=60)
        msg = json.loads(raw)
        action = msg.get("action", "")

        # ── Raum erstellen ──────────────────────────────────────────────────
        if action == "create":
            room_code  = gen_code()
            player_idx = 0
            rooms[room_code] = [ws, None]
            await ws.send(json.dumps({
                "type": "waiting", "room": room_code, "player": "X"
            }))
            print(f"[+] Raum {room_code} erstellt")

            # Warte bis Gegner beitritt (max. 10 Minuten)
            for _ in range(6000):
                await asyncio.sleep(0.1)
                if rooms.get(room_code, [None, None])[1] is not None:
                    break
            else:
                await ws.send(json.dumps({
                    "type": "error", "msg": "Timeout – kein Gegner beigetreten"
                }))
                return

            await ws.send(json.dumps({"type": "start", "player": "X"}))

        # ── Raum beitreten ──────────────────────────────────────────────────
        elif action == "join":
            room_code = msg.get("room", "").upper().strip()
            if room_code not in rooms or rooms[room_code][1] is not None:
                await ws.send(json.dumps({
                    "type": "error",
                    "msg": "Raum nicht gefunden oder bereits voll"
                }))
                return
            player_idx = 1
            rooms[room_code][1] = ws
            await ws.send(json.dumps({
                "type": "start", "room": room_code, "player": "O"
            }))
            print(f"[+] Spieler O tritt Raum {room_code} bei")

        else:
            return

        # ── Nachrichten weiterleiten ────────────────────────────────────────
        other_idx = 1 - player_idx
        async for raw in ws:
            other = rooms.get(room_code, [None, None])[other_idx]
            if other:
                try:
                    await other.send(raw)
                except Exception:
                    break

    except (asyncio.TimeoutError, websockets.exceptions.ConnectionClosed):
        pass
    except Exception as e:
        print(f"[!] Fehler: {e}")
    finally:
        if room_code and room_code in rooms:
            other_idx = 1 - (player_idx if player_idx is not None else 0)
            other = rooms[room_code][other_idx]
            if other:
                try:
                    await other.send(json.dumps({"type": "disconnect"}))
                except Exception:
                    pass
            del rooms[room_code]
            print(f"[-] Raum {room_code} geschlossen")


async def main():
    port = int(os.environ.get("PORT", 8765))
    print(f"Server läuft auf Port {port}")
    async with websockets.serve(handle, "0.0.0.0", port):
        await asyncio.Future()   # läuft für immer


if __name__ == "__main__":
    asyncio.run(main())
