from django.shortcuts import render
import json
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .agents import build_workflow # On importe ton graphe !

# On compile le workflow une seule fois au démarrage du serveur
app_langgraph = build_workflow()

@api_view(['POST'])
def generer_dashboard(request):
    # 1. Récupérer la question envoyée par React
    question = request.data.get('question')
    
    if not question:
        return Response({"erreur": "Aucune question fournie."}, status=400)

    print(f"Nouvelle requête reçue : {question}")

    # 2. Préparer l'état initial pour LangGraph
    inputs = {
        "question_utilisateur": question,
        "schema_db": "",
        "kpis_proposes": "",
        "donnees_brutes": {},
        "dashboard_json": "",
        "erreurs": "",
        "tentatives": 0
    }

    try:
        # 3. Lancer les agents IA
        resultat = app_langgraph.invoke(inputs)
        
        # 4. Le LLM renvoie une chaîne de caractères (String). 
        # On la transforme en vrai objet JSON Python avant de l'envoyer.
        json_final = json.loads(resultat["dashboard_json"])
        
        return Response(json_final, status=200)

    except Exception as e:
        print(f"Erreur lors de l'exécution : {e}")
        return Response({"erreur": "Une erreur est survenue lors de la génération."}, status=500)
