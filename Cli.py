from prompt_toolkit import PromptSession
from prompt_toolkit.completion import Completer, Completion
from rich.console import Console
from rich.table import Table
import requests
import urllib3, warnings

# Désactiver les avertissements HTTPS auto-signé
warnings.filterwarnings("ignore", category=urllib3.exceptions.InsecureRequestWarning)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

console = Console()
BASE_URL = "http://127.0.0.1:8080"
VERIFY_SSL = False  # car self-signed
current_agent_id = None

def list_agents():
    r = requests.get(f"{BASE_URL}/agent/list", verify=VERIFY_SSL)
    data = r.json()

    table = Table(title="Agents")
    table.add_column("ID")
    table.add_column("Hostname")
    table.add_column("OS")
    table.add_column("IP")
    table.add_column("Status")

    for agent_id, info in data.items():
        table.add_row(
            agent_id,
            info["info"]["hostname"],
            info["info"]["os"],
            info["info"]["ip"],
            info.get("status", "unknown")
        )
    console.print(table)

def send_command(cmd: str):
    if not current_agent_id:
        console.print("[red]Aucun agent sélectionné. Utilise 'use <agent_id>'[/]")
        return
    r = requests.post(f"{BASE_URL}/task", json={
        "agent_id": current_agent_id,
        "command": cmd
    }, verify=VERIFY_SSL)
    console.print(r.json())

def show_tasks():
    if not current_agent_id:
        console.print("[red]Sélectionne un agent.[/]")
        return
    r = requests.get(f"{BASE_URL}/task/{current_agent_id}", verify=VERIFY_SSL)
    for t in r.json():
        console.print(f"- [green]{t}[/]")

def show_results():
    r = requests.get(f"{BASE_URL}/agent/list", verify=VERIFY_SSL)
    results = r.json().get(current_agent_id, {}).get("results", [])
    for res in results:
        console.print(f"[cyan]{res}[/]")

# ---- Autocomplétion dynamique ----
class SimpleCCCompleter(Completer):
    def get_completions(self, document, complete_event):
        text = document.text_before_cursor.strip()
        parts = text.split()

        commands = ["help", "exit", "agents", "use", "send", "results", "tasks", "back"]

        # Première commande → suggère les commandes
        if len(parts) == 1 and not text.endswith(" "):
            for cmd in commands:
                if cmd.startswith(parts[0]):
                    yield Completion(cmd, start_position=-len(parts[0]))
            return

        # Après "use " → suggère les IDs d'agents
        if parts[0] == "use":
            agent_prefix = "" if text.endswith(" ") else parts[-1]
            try:
                r = requests.get(f"{BASE_URL}/agent/list", verify=VERIFY_SSL, timeout=3)
                data = r.json()
                for agent_id in data.keys():
                    if agent_id.startswith(agent_prefix):
                        yield Completion(agent_id, start_position=-len(agent_prefix))
            except:
                pass
            return

        # Sinon → pas d'autocomplétion spécifique
        return

def prompt_loop():
    global current_agent_id
    current_agent_hostname = None  # Nouveau : pour afficher le hostname
    session = PromptSession(completer=SimpleCCCompleter())

    while True:
        # Si on a un agent sélectionné → afficher le hostname au lieu de l'ID
        if current_agent_hostname:
            prefix = f"[{current_agent_hostname}]"
        else:
            prefix = "SIMPLECC"

        try:
            cmd = session.prompt(f"{prefix} > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break

        if cmd in ["exit", "quit"]:
            break
        elif cmd == "help":
            console.print("""
[bold cyan]Commandes disponibles :[/]
  agents               → Lister les agents
  use <agent_id>       → Sélectionner un agent
  send <cmd>           → Envoyer une commande
  results              → Afficher les résultats
  tasks                → Voir les tâches en attente
  back                 → Désélectionner l’agent
  exit / quit          → Quitter
""")
        elif cmd.startswith("agents"):
            list_agents()
        elif cmd.startswith("use "):
            _, agent = cmd.split(maxsplit=1)
            current_agent_id = agent

            # Récupérer le hostname depuis l’API
            try:
                r = requests.get(f"{BASE_URL}/agent/list", verify=VERIFY_SSL, timeout=3)
                data = r.json()
                if agent in data:
                    current_agent_hostname = data[agent]["info"]["hostname"]
                else:
                    current_agent_hostname = agent  # fallback si non trouvé
            except:
                current_agent_hostname = agent  # fallback

            console.print(f"[green]Agent sélectionné : {current_agent_hostname}[/]")
        elif cmd == "back":
            current_agent_id = None
            current_agent_hostname = None
        elif cmd.startswith("send "):
            _, command = cmd.split(" ", 1)
            send_command(command)
        elif cmd == "tasks":
            show_tasks()
        elif cmd == "results":
            show_results()
        elif cmd == "":
            continue
        else:
            console.print(f"[red]Commande inconnue : {cmd}[/]")

if __name__ == "__main__":
    prompt_loop()