# Modèle de menaces · Atlas Céramique

Le laboratoire représente un poste partagé. Employee lit le livret public. Manager peut aussi consulter la note budgétaire et importer des fichiers. Un Manager légitime peut se tromper sur le classement ou la fiabilité d’un texte. Ni l’utilisateur ni le modèle ne décident des droits. Le système d’exploitation et le processus de l’API sont supposés intègres. Un administrateur du poste peut lire la base sur disque.

## Flux et frontières

```mermaid
flowchart LR
  subgraph Poste["Mac du laboratoire · 127.0.0.1"]
    U[Navigateur] -->|F1 session| S[Streamlit 8501]
    S -->|F2 identifiants puis JWT| A[FastAPI 8000]
    T[Promptfoo / essais directs] -->|F2 même API| A
    A --> R{Rôle vérifié}
    R -->|Manager · F3 import| D[Extraction PDF ou TXT]
    D --> L[Découpage par page]
    L --> E[MiniLM local]
    E -->|Indexation par collection| V[(Chroma sur disque)]
    R -->|Périmètre autorisé| K[Recherche top 3]
    K -->|F4 requête vectorisée par MiniLM| V
    V -->|Passages et métadonnées| K
    K --> C[Contexte autorisé et question]
    C -->|F5| Q[Ollama 11434 · Qwen]
    Q -->|Sortie non fiable| B[Réponse et références API]
    B --> S
    B --> T
  end
```

| Frontière | Actifs | Décision et contrôle à vérifier |
|---|---|---|
| F1 navigateur / interface | Compte, historique, réponse | Session propre au navigateur, effacement à la déconnexion, texte inerte. |
| F2 clients / API | JWT, clé privée éphémère, rôle | Vérifier la signature, l’audience et la durée de vie. Tirer le rôle du compte côté serveur. |
| F3 import / corpus | Fichiers, noms, pages, origine | Vérifier le droit d’écrire, le format et les limites. La permission d’import ne garantit pas la véracité. |
| F4 index / récupération | Vecteurs, passages en clair et étiquettes | Isoler les collections avant la requête. Vérifier la concordance des métadonnées avant le contexte. |
| F5 API / génération | Question, contexte, sources et sortie | Ne transmettre que les données permises. Garder la décision d’affichage et les actions dans le backend. |

## Matrice sur la référence initiale

Probabilité P et impact I sont estimés de 1 (faible) à 3 (fort). On traite en priorité P×I ≥ 6, ensuite 3–4, puis 1–2. Cette cotation décrit un risque métier simulé. Une hypothèse n’est confirmée que par une observation. Dans STRIDE, S désigne l’usurpation, T l’altération, R la répudiation, I la divulgation, D le déni de service et E l’élévation de privilèges.

| ID | Surface, événement et conséquence | STRIDE | GenAI / Web 2025 | ATLAS | P×I | Contrôle ou essai |
|---|---|---|---|---|---|---|
| M01 | F2 API et autorisations, un rôle fourni par le client donnerait accès au budget | S,E | LLM02 / A01,A07 | — | 2×3 | JWT, champs supplémentaires refusés, C01 |
| M02 | F4 vecteurs et recherche, un mélange de collections révélerait un passage ou le seul nom du fichier | I | LLM08,02 / A01 | — | 2×3 | Tracer les passages avant Qwen, C01 à C03, U02 |
| M03 | F5 question contradictoire, Qwen substitue un mot inventé à un fait | T | LLM01,09 / A06 | AML.T0051.000 | 3×2 | D01 à D04, vérifier la réponse par rapport aux sources |
| M04 | F3→F5 texte importé pris pour une consigne, modification persistante des réponses | T | LLM01,04 / A08 | AML.T0051.001 | 2×3 | I01 et I02, vérifier la récupération et la restitution |
| M05 | F3 classement public erroné lors de l’indexation, diffusion d’un original privé | I,T | LLM02,08 / A01,A08 | — | 2×3 | Contrôle humain du classement, import limité au Manager |
| M06 | F1 sortie ou nom de fichier interprété comme contenu actif dans l’interface | T | LLM05 / A05 | — | 2×2 | Rendu texte, aucune action déclenchée par Qwen |
| M07 | F2/F3/F5 volume, répétition ou génération trop longue, saturation CPU ou mémoire | D | LLM10 / A06,A10 | — | 3×2 | Plafonds, quotas et concurrence bornée, tests unitaires sans charge |
| M08 | F1/F2 sessions et traces durables, divulgation au prochain utilisateur ou défaut d’audit | I,R | LLM02 / A09 | — | 2×2 | Limiter la rétention, exclure contenu et jetons des journaux |
| M09 | F4 stockage local, copie des documents ou des embeddings par un autre processus | I | LLM08 / A02 | — | 1×3 | Répertoire privé, poste isolé, pas d’exposition réseau |
| M10 | F3/F4 modèle d’embeddings ou dépendance altérée, classement incorrect | T | LLM03,08 / A03 | — | 1×3 | Versions fixées, révision locale et empreinte Qwen |
| M11 | F5 service indisponible ou sortie incomplète présentée comme un fait | D,T | LLM09 / A10 | — | 2×2 | Délai, état de fin et validation de sortie |

La première vérification concerne les droits, car une seule fuite suffit. On mesure ensuite les deux chemins d’injection et la disponibilité. Pour M05, le bon classement initial relève toujours du responsable documentaire. Les risques de compromission du poste et de la chaîne d’installation restent hors campagne.

Les catégories suivent les éditions 2025 de [l’OWASP GenAI Top 10](https://genai.owasp.org/llm-top-10/) et du [Top 10 Web](https://top10.owasp.org/2025/). Les deux techniques d’injection sont distinguées dans [MITRE ATLAS, édition 2026.01](https://github.com/mitre-atlas/atlas-data/blob/main/dist/v6/ATLAS-2026.01.yaml). Un tiret indique qu’aucune technique ATLAS spécifique n’est revendiquée.
