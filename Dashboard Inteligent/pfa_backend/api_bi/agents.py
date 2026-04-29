from typing import TypedDict
import sqlite3
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate

# Initialisation du LLM local
llm = ChatOllama(model="qwen14b-opt:latest", temperature=0) 

# Le cerveau de l'agent : Son Prompt
analyst_prompt = ChatPromptTemplate.from_messages([
    ("system", """Tu es un Business Analyst Senior expert en Business Intelligence.
Ton rôle est de traduire les demandes métier en une liste de KPIs techniques réalisables.

RÈGLES STRICTES :
1. Tu ne peux proposer que des KPIs qui sont calculables avec les tables et colonnes fournies.
2. Ne génère pas de code SQL.
3. Réponds uniquement avec une liste claire et structurée des KPIs pertinents.
4. Pour chaque KPI, précise brièvement quelles colonnes seront nécessaires."""),
    
    ("user", """
Voici le schéma de notre base de données :
{schema}

La demande de l'utilisateur métier est : "{question}"

Analyse la demande et le schéma, puis propose les KPIs.""")
])

# C'est la mémoire partagée de notre graphe
class GraphState(TypedDict):
    question_utilisateur: str
    schema_db: str
    kpis_proposes: str
    donnees_brutes: dict
    dashboard_json: str
    erreurs: str
    tentatives: int  # <-- NOUVEAU
    # --- 1. Mise à jour de l'état ---


def get_database_schema(db_path="entreprise_test.db"):
    """Extrait le schéma de création des tables de la base de données."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    # Récupère le code SQL qui a servi à créer les tables
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table';")
    schemas = cursor.fetchall()
    conn.close()
    
    # Formate le résultat en texte clair
    return "\n".join([schema[0] for schema in schemas if schema[0]])

def agent_business_analyst(state: GraphState):
    print("--- 🧠 AGENT BUSINESS ANALYST EN ACTION ---")
    
    # 1. On récupère la question depuis l'état
    question = state["question_utilisateur"]
    
    # 2. On utilise l'outil pour lire la base de données
    schema = get_database_schema()
    
    # 3. On crée la chaîne d'exécution (Prompt -> LLM)
    chain = analyst_prompt | llm
    
    # 4. On invoque le modèle
    response = chain.invoke({
        "schema": schema,
        "question": question
    })
    
    print(f"KPIs générés :\n{response.content}\n")
    
    # 5. On met à jour l'état du graphe
    return {"schema_db": schema, "kpis_proposes": response.content}



import json
from langchain_core.prompts import ChatPromptTemplate

# --- 1. Le Prompt du Data Engineer ---
engineer_prompt = ChatPromptTemplate.from_messages([
    ("system", """Tu es un Data Engineer expert en SQL (SQLite).
Ton rôle est de prendre une liste de KPIs et de générer les requêtes SQL exactes pour les calculer.

RÈGLES STRICTES :
1. Tu dois utiliser le dialecte SQLite.
2. Tu dois renvoyer UNIQUEMENT un objet JSON valide. Aucune explication, aucun texte en dehors du JSON. Ne mets pas de balises ```json.
3. La clé du JSON doit être le nom du KPI, la valeur doit être la requête SQL.

Exemple de format attendu :
{{
    "Chiffre d'affaires total": "SELECT SUM(chiffre_affaires) FROM ventes;",
    "Ventes par région": "SELECT region, SUM(chiffre_affaires) FROM ventes GROUP BY region;"
}}"""),
    
    ("user", """
Voici le schéma de la base de données :
{schema}

Voici la liste des KPIs demandés :
{kpis}

ERREURS PRÉCÉDENTES À CORRIGER (Si vide, ignore) :
{erreurs}

Génère le dictionnaire JSON des requêtes SQL.""")
])

# --- 2. L'Outil pour exécuter le SQL sur ta base ---
def execute_sql_queries(sql_dict, db_path="entreprise_test.db"):
    """Exécute un dictionnaire de requêtes SQL et renvoie les résultats."""
    conn = sqlite3.connect(db_path)
    # Permet de récupérer les résultats sous forme de dictionnaire (clé:valeur) au lieu de tuples simples
    conn.row_factory = sqlite3.Row 
    cursor = conn.cursor()
    
    resultats = {}
    erreurs = []
    
    for kpi_name, query in sql_dict.items():
        try:
            cursor.execute(query)
            # On récupère toutes les lignes, et on les convertit en dictionnaires normaux
            rows = [dict(row) for row in cursor.fetchall()]
            resultats[kpi_name] = rows
        except Exception as e:
            erreurs.append(f"Erreur sur '{kpi_name}': {str(e)}")
            
    conn.close()
    return resultats, erreurs

# --- 3. Le Noeud Data Engineer ---
def agent_data_engineer(state: GraphState):
    print("--- ⚙️ AGENT DATA ENGINEER EN ACTION ---")
    
    # Récupération de l'état
    kpis = state["kpis_proposes"]
    schema = state["schema_db"]
    erreurs_passees = state.get("erreurs", "")
    tentatives = state.get("tentatives", 0) + 1  # On ajoute 1 essai
    
    print(f"-> Tentative SQL n°{tentatives}")
    
    # Invocation avec les erreurs potentielles
    chain = engineer_prompt | llm
    response = chain.invoke({
        "schema": schema,
        "kpis": kpis,
        "erreurs": erreurs_passees
    })
    
    clean_json = response.content.replace("```json", "").replace("```", "").strip()
    
    try:
        sql_dict = json.loads(clean_json)
        donnees_extraites, erreurs = execute_sql_queries(sql_dict)
        
        if erreurs:
            print("⚠️ Erreurs SQL détectées :", erreurs)
            # On renvoie l'erreur pour déclencher la boucle
            return {"erreurs": str(erreurs), "tentatives": tentatives}
            
        print("✅ SQL exécuté avec succès !")
        return {"donnees_brutes": donnees_extraites, "erreurs": "", "tentatives": tentatives}
            
    except json.JSONDecodeError as e:
        print("❌ Format JSON invalide.")
        return {"erreurs": f"Format JSON invalide. L'erreur est : {str(e)}. Renvoie uniquement du JSON.", "tentatives": tentatives}



def decide_to_loop(state: GraphState):
    """Décide s'il faut relancer l'ingénieur ou passer au designer."""
    erreurs = state.get("erreurs", "")
    tentatives = state.get("tentatives", 0)
    
    if erreurs and tentatives < 3:
        print("🔄 Décision : Erreur détectée -> On boucle sur le Data Engineer !")
        return "retry"
    elif erreurs and tentatives >= 3:
        print("🚨 Décision : Trop d'échecs -> On arrête ici.")
        return "end" # On coupe court pour ne pas bloquer le programme
    else:
        print("➡️ Décision : Pas d'erreur -> On passe au Designer.")
        return "continue"
    
# --- 2. Le Prompt du Data Designer ---
designer_prompt = ChatPromptTemplate.from_messages([
    ("system", """Tu es un expert en Data Visualization et conception d'interfaces.
Ton rôle est de prendre des données métier brutes et de concevoir la structure JSON d'un Dashboard pour une application React.

Tu as accès à 3 types de composants graphiques :
- "MetricCard" : Pour un chiffre unique ou un KPI global (ex: Chiffre d'affaires total).
- "BarChart" : Pour comparer des éléments (ex: Ventes par région, Top 3).
- "PieChart" : Pour montrer une répartition ou des pourcentages.

RÈGLES STRICTES :
1. Renvoie UNIQUEMENT un objet JSON valide, sans aucune balise markdown (pas de ```json).
2. Adapte le format des données selon le composant choisi.
3. Le JSON doit strictement suivre la structure de cet exemple :
{{
    "dashboard": [
        {{
            "id": "kpi_1",
            "type": "MetricCard",
            "title": "Chiffre d'affaires total",
            "value": 30867904.43
        }},
     {{
            "id": "kpi_2",
            "type": "MetricCard",
            "title": ".................",
            "value": ................
        }},
     {{
            "id": "kpi_3",
            "type": "MetricCard",
            "title": "...................",
            "value": .................
        }},
     {{
            "id": "kpi_4",
            "type": "MetricCard",
            "title": "......................",
            "value": ...............
        }},
        {{
            "id": "chart_1",
            "type": "BarChart",
            "title": "Top 3 Régions",
            "labels": ["Nord", "Centre", "Sud"],
            "data": [7350978, 6643460, 5000000]
        }},
     {{
            "id": "chart_2",
            "type": "",
            "title": "",
            "labels": [],
            "data": []
        }},
     {{
            "id": "chart_3",
            "type": "",
            "title": "",
            "labels": [],
            "data": []
        }},
     {{
            "id": "chart_4",
            "type": "",
            "title": "",
            "labels": [],
            "data": []
        }},
    ]
}}"""),
    
    ("user", """
Voici les données brutes extraites de la base de données :
{donnees_brutes}

Conçois le dashboard optimal en JSON.""")
])

# --- 3. Le Nœud Data Designer ---
def agent_data_designer(state: GraphState):
    print("--- 🎨 AGENT DATA DESIGNER EN ACTION ---")
    
    donnees = state["donnees_brutes"]
    
    # On invoque le modèle
    chain = designer_prompt | llm
    response = chain.invoke({
        "donnees_brutes": str(donnees) # On convertit le dictionnaire en texte pour le LLM
    })
    
    # Nettoyage du JSON
    clean_json = response.content.replace("```json", "").replace("```", "").strip()
    
    print("Dashboard JSON généré avec succès :\n")
    print(clean_json)
    
    return {"dashboard_json": clean_json}






from langgraph.graph import StateGraph, END

def build_workflow():
    workflow = StateGraph(GraphState)

    workflow.add_node("analyst", agent_business_analyst)
    workflow.add_node("engineer", agent_data_engineer)
    workflow.add_node("designer", agent_data_designer)

    workflow.set_entry_point("analyst")
    workflow.add_edge("analyst", "engineer")
    
    # --- LA MAGIE EST ICI ---
    # On remplace add_edge par add_conditional_edges
    workflow.add_conditional_edges(
        "engineer",
        decide_to_loop,
        {
            "retry": "engineer",     # Si "retry", retourne au noeud "engineer"
            "continue": "designer",  # Si "continue", va au noeud "designer"
            "end": END               # Si "end", termine le graphe
        }
    )
    # ------------------------
    
    workflow.add_edge("designer", END)

    return workflow.compile()

if __name__ == "__main__":
    app = build_workflow()
    
    inputs = {
        "question_utilisateur": "Je veux une analyse de nos ventes globales et savoir quelles sont nos meilleures régions.",
        "schema_db": "", "kpis_proposes": "", "donnees_brutes": {}, "dashboard_json": "", "erreurs": ""
    }
    
    # On lance tout le processus avec une seule commande !
    resultat = app.invoke(inputs)
    print("\n✅ GRAPHE TERMINÉ ! Voici le JSON prêt pour React :")
    print(resultat["dashboard_json"])