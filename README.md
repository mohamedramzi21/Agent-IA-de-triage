# Agent de triage d’incidents IA

Ce projet contient une API Flask de démonstration et un agent de triage piloté par DeepSeek. La configuration Render par défaut fonctionne sans Cloud Run, sans compte de facturation Google Cloud et sans base de données.

## Architecture

```text
Un service web Render (Flask + Gunicorn)
├── GET  /health   → contrôle de santé Render
├── GET  /         → état du service de démonstration payment-api
├── GET  /pay       → simulation d’un paiement
├── GET  /crash     → génère une erreur de démonstration et la conserve en mémoire
└── POST /triage    → endpoint protégé qui appelle l’agent DeepSeek
                       ├── get_service_status()   → état de l’application Flask
                       ├── query_recent_errors()  → incidents dans le buffer local
                       └── check_error_pattern()  → classification déterministe
```

Le modèle choisit les outils, mais c’est le code Python qui les exécute et renvoie leurs résultats au modèle. Le rapport RCA est retourné dans la réponse JSON de `POST /triage`. L’ancien lancement CLI reste disponible pour le backend Google Cloud facultatif.

## Fichiers principaux

- `buggy-service/main.py` : routes Flask de démonstration et collecte des erreurs.
- `render_app.py` : entrée Render et endpoint de triage protégé.
- `triage-agent/triage_agent.py` : boucle d’appels d’outils, prompt SRE et génération du rapport.
- `triage-agent/tools.py` : état du service, lecture des incidents et détection de motifs.
- `triage-agent/incident_store.py` : buffer mémoire partagé entre les routes Flask et les outils.
- `render.yaml` : Blueprint Render, commandes, variables et health check.
- `requirements.txt` : dépendances réunies nécessaires au service Render.
- `architecture.html` : schéma visuel du flux de triage.

Le projet ne contient pas de connexion PostgreSQL ni d’intégration Gemini. Le modèle configuré est DeepSeek. Le SDK Python Anthropic reste utilisé uniquement pour le format d’API compatible de DeepSeek.

## Tester en local sous Windows / PowerShell

Les commandes de cette section se lancent depuis le dossier racine du projet. Le serveur Flask local a besoin d’une vraie clé DeepSeek pour effectuer le triage. Le serveur Render, lui, utilise Gunicorn sous Linux ; ne lance pas sa commande Gunicorn dans PowerShell.

### 1. Installer les dépendances

```powershell
python -m pip install -r requirements.txt
```

### 2. Configurer les secrets et démarrer le serveur

Dans la **première fenêtre PowerShell**, configure la clé DeepSeek, le mode local et le port. La clé est saisie en entrée masquée et n’est pas inscrite dans le README :

```powershell
$secureKey = Read-Host "Clé API DeepSeek" -AsSecureString
$keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try {
    $env:DEEPSEEK_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer)
}
$env:INCIDENT_BACKEND = "local"
$env:PORT = "8080"
$env:TRIAGE_API_TOKEN = [guid]::NewGuid().ToString("N")
Write-Host "Jeton de triage à copier dans la deuxième fenêtre : $env:TRIAGE_API_TOKEN"
python .\render_app.py
```

Garde cette fenêtre ouverte. L’avertissement Flask concernant le serveur de développement est normal en local ; Render utilisera Gunicorn.

### 3. Vérifier `/health`

Dans une **deuxième fenêtre PowerShell**, depuis le dossier du projet :

```powershell
Invoke-RestMethod http://127.0.0.1:8080/health
```

Réponse attendue : `status` vaut `ok` et `service` vaut `incident-triage-agent`.

### 4. Générer l’incident simulé

`/crash` renvoie volontairement HTTP 500 et place un incident de démonstration dans le buffer mémoire. Cette vérification confirme bien le code HTTP, y compris si une erreur différente survient :

```powershell
$crashStatus = 200
try {
    Invoke-RestMethod http://127.0.0.1:8080/crash | Out-Null
} catch {
    if ($_.Exception.Response) {
        $crashStatus = [int]$_.Exception.Response.StatusCode
    } else {
        throw
    }
}
if ($crashStatus -ne 500) {
    throw "HTTP 500 attendu pour /crash ; code reçu : $crashStatus"
}
Write-Host "HTTP 500 confirmé ; incident enregistré."
```

### 5. Appeler l’API de triage

Dans la deuxième fenêtre, saisis le jeton affiché dans la première. Ne remplace pas cette valeur par ta clé DeepSeek : ce sont deux secrets différents.

```powershell
$token = Read-Host "Jeton de triage affiché dans la fenêtre du serveur"
$headers = @{ Authorization = "Bearer $token" }
$body = @{ service_name = "payment-api" } | ConvertTo-Json
$response = Invoke-RestMethod `
    -Method Post `
    -Uri "http://127.0.0.1:8080/triage" `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
$response.report
```

La réponse contient le rapport RCA généré par DeepSeek. Chaque nouvel appel à `/triage` effectue un nouvel appel au modèle. L’incident est simulé ; ses informations ne décrivent pas une base PostgreSQL ou un déploiement réel.

`/triage` renvoie HTTP 401 si le jeton Bearer ne correspond pas et HTTP 503 si le jeton ou la clé DeepSeek n’est pas configuré.

## Déployer depuis GitHub sur Render

1. Pousse le dépôt sur GitHub sans y inclure de fichier `.env` ni de clé.
2. Dans Render, choisis **New → Blueprint** et connecte le dépôt GitHub.
3. Render détecte le fichier `render.yaml`. Sélectionne le plan **Free**.
4. Quand Render le demande, renseigne `DEEPSEEK_API_KEY` avec ta clé réelle. Render génère `TRIAGE_API_TOKEN` automatiquement.
5. Lance le déploiement. Render installe les dépendances et démarre le service avec la commande ci-dessous.
6. Vérifie `https://<nom-du-service>.onrender.com/health`. Utilise `/crash` pour créer un incident de démonstration, puis appelle `POST /triage` avec l’en-tête `Authorization: Bearer <TRIAGE_API_TOKEN>`.

**Commande de démarrage exacte :**

```bash
gunicorn render_app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 300
```

Cette commande est exécutée par Render sur Linux ; ne la lance pas directement dans PowerShell. Pour démarrer l’application localement sous Windows, utilise `python .\\render_app.py` comme indiqué dans la section précédente. Si tu veux choisir un port local, définis-le avec `$env:PORT = "8080"` avant de lancer Python.

Render déclenche automatiquement un nouveau déploiement lors des pushes sur la branche configurée.

## Variables d’environnement

| Variable | Obligatoire | Usage |
|---|---:|---|
| `DEEPSEEK_API_KEY` | Oui | Authentifie les appels du modèle DeepSeek. À définir dans Render, jamais dans Git. |
| `TRIAGE_API_TOKEN` | Oui pour utiliser `/triage` | Protège l’endpoint qui déclenche l’analyse. Généré par le Blueprint Render. |
| `DEEPSEEK_MODEL` | Non | Modèle DeepSeek ; valeur par défaut : `deepseek-flash`. |
| `INCIDENT_BACKEND` | Non | `local` par défaut sur Render. `google_cloud` active l’ancien backend GCP optionnel. |
| `PORT` | Fournie par Render | Port HTTP ; l’application écoute aussi sur `0.0.0.0`. |
| `DATABASE_URL` | Non utilisée | Aucune base de données n’est nécessaire dans l’architecture actuelle. |

Le fichier `.env.example` liste la configuration locale sans contenir de secret. L’application ne charge pas automatiquement les fichiers `.env` ; définis les variables dans le shell ou dans les paramètres du service Render.

## Backend Google Cloud facultatif

Le chemin Render par défaut n’utilise ni l’API Cloud Run ni Cloud Logging. Pour conserver l’ancien backend comme option hors Render, lance `python -m pip install -r requirements.txt -r triage-agent/requirements-gcp.txt`, définis `INCIDENT_BACKEND=google_cloud`, configure l’authentification Google Cloud et rends la commande `gcloud` disponible. Ce mode exige les permissions GCP correspondantes ; il n’est pas requis pour le déploiement Render.

## Sécurité et limites

- `/health` ne déclenche aucun appel au modèle.
- `/triage` est protégé par un jeton Bearer et les erreurs d’API ne consignent ni leur texte ni les en-têtes de requête.
- `.env`, les environnements virtuels et les rapports générés sont ignorés par Git.
- `/crash` est un endpoint public de démonstration qui produit intentionnellement des erreurs.
- Le buffer d’incidents est en mémoire, limité en taille et non persistant. Les incidents disparaissent lors d’un redémarrage, d’un redéploiement ou de la mise en veille Render.
- Le plan gratuit Render met en veille le service après 15 minutes sans trafic ; le premier réveil peut prendre environ une minute. Le quota indiqué par Render est de 750 heures d’instance gratuites par espace de travail et par mois.
- Le stockage du système de fichiers Render est éphémère. Ce projet n’utilise pas de PostgreSQL ; une base externe pourra être ajoutée ultérieurement via `DATABASE_URL` si une persistance durable devient nécessaire.
- L’offre gratuite est adaptée à une démonstration, pas à un service de production avec garantie de disponibilité. L’utilisation de l’API DeepSeek reste soumise aux conditions et tarifs de DeepSeek.

Pour les règles à jour, consulte [les limites des services gratuits Render](https://render.com/docs/free) et [le déploiement d’une application Flask](https://render.com/docs/deploy-flask).

