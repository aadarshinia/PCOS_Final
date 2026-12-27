PCOS COMPASS - AI ASSISTANT UPDATE

FILES
- app2_updated.py: updated FastAPI backend. Rename this to app2.py when replacing your existing backend.
- index_ai_updated.html: updated dashboard frontend. Rename this to index.html when replacing your existing frontend.
- pcos_knowledge_base.py: new curated source library. Keep this file in the same folder as app2.py.

BEFORE REPLACING ANYTHING
1. Stop your local server with Ctrl+C in the terminal.
2. Make a backup copy of your current app2.py and index.html.
3. Copy the three files above into your Betterminds_Project folder.
4. Rename app2_updated.py to app2.py and index_ai_updated.html to index.html.
5. Do not rename or move pcos_knowledge_base.py.
6. Keep your existing .env file, database, model files, and other project files unchanged.

START THE APP
Open a terminal in your project folder and run:
python -m uvicorn app2:app --reload --host 127.0.0.1 --port 8001
Then open:
http://127.0.0.1:8001/app

WHAT CHANGED
- The AI no longer queries or automatically sends symptom-tracker entries to Groq.
- The AI receives only the chat messages the user deliberately sends.
- Chat requests are limited to user/assistant roles, 500 characters per message, and a short conversation window.
- A small curated PCOS knowledge library provides excerpts and source links from NICHD and international PCOS guidance.
- The assistant is instructed not to diagnose, prescribe, invent sources, or apply adult PCOS diagnostic criteria to adolescents.
- The chat page now explains that messages are processed by Groq and advises users not to enter identifying information.
- The chat displays links to the reviewed sources used for the answer.

IMPORTANT LIMITATION
This is a prototype educational assistant, not a medical device, clinical decision-support system, or substitute for professional care. Its knowledge library is small and manually curated; it is not a live guideline feed and should be reviewed periodically by qualified people before public or clinical use.
