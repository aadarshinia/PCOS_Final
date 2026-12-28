# app2.py
import os
import threading
import webbrowser
from pathlib import Path
import pandas as pd
from datetime import datetime
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import FileResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from pwdlib import PasswordHash
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from openai import OpenAI
from dotenv import load_dotenv
from sqlalchemy.orm import Session
from fastapi import Depends
from database import SessionLocal, User, SymptomEntryDB

# Import prediction function from predict.py
from predict import predict_pcos_risk

# Load environment variables (.env file)
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
app = FastAPI(title="PCOS-AI Backend API")
# Password hashing
password_hash = PasswordHash.recommended()

# Session secret: set SESSION_SECRET in your .env file.
# The fallback is for local development only.
SESSION_SECRET = os.getenv(
    "SESSION_SECRET",
    "local-development-secret-change-this"
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=False,  # Local development only; use HTTPS in production.
)
def get_db():
    """Provide a database session for one request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
def hash_password(password: str) -> str:
    """Hash a password before storing it in the database."""
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Check a submitted password against its stored hash."""
    return password_hash.verify(password, hashed_password)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
):
    """Return the logged-in user or reject the request."""
    user_id = request.session.get("user_id")

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in to continue."
        )

    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        request.session.clear()
        raise HTTPException(
            status_code=401,
            detail="Account not found. Please log in again."
        )

    return user

# Enable CORS for local HTML/JS frontend calls
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# In-memory storage for symptom tracking (session store)



# =========================================================
# 📋 DATA SCHEMAS (Pydantic Models)
# =========================================================

class ProfileData(BaseModel):

    # -------------------------
    # Basic Information
    # -------------------------

    age: int

    height: float

    weight: float

    # -------------------------
    # Hormonal Tests
    # -------------------------

    testosterone: float = 35

    lh: float = 5

    fsh: float = 5

    amh: float = 4

    tsh: float = 2

    rbs: float = 90

    # -------------------------
    # Ultrasound
    # -------------------------

    follicle_count: int = 8

    # -------------------------
    # Menstrual Health
    # -------------------------

    cycle_length: int = 28

    irregular_periods: bool = False

    # -------------------------
    # Symptoms
    # -------------------------

    acne: bool = False

    hair_growth: bool = False

    hair_loss: bool = False

    weight_gain: bool = False

    skin_darkening: bool = False

    # -------------------------
    # Lifestyle
    # -------------------------

    fast_food: bool = False

    exercise: bool = True

    vitamin_d: float = 30

    waist_hip_ratio: float = 0.85

class RiskAssessmentRequest(BaseModel):
    profile: ProfileData

class SymptomEntry(BaseModel):
    period_start: str = ""
    period_end: str = ""
    pain: int = 0
    acne: str = "none"
    mood: str = "neutral"
    energy: int = 0
    weight: Optional[float] = None
    sleep: float = 0
    medication: str = ""
    notes: str = ""

class ChatMessage(BaseModel):
    # Only user/assistant turns are accepted; clients cannot inject system prompts.
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)

class ChatRequest(BaseModel):
    # Keep the request small and bounded to control cost and prompt injection surface.
    messages: List[ChatMessage] = Field(min_length=1, max_length=12)
class SignupRequest(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str

# =========================================================
# 🚀 ROUTING & PAGE ENDPOINTS
# =========================================================
@app.get("/login")
def serve_login_page():
    """Serve the login and signup page."""
    return FileResponse(str(BASE_DIR / "login.html"))


@app.post("/api/auth/signup")
def signup(
    data: SignupRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Create an account and sign the new user in."""
    name = data.name.strip()
    email = data.email.strip().lower()
    password = data.password

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Please enter your name."
        )

    if len(password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters."
        )

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    user = User(
        name=name,
        email=email,
        hashed_password=hash_password(password),
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    request.session.clear()
    request.session["user_id"] = user.id

    return {
        "message": "Account created successfully.",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
        },
    }


@app.post("/api/auth/login")
def login(
    data: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Verify credentials and start a login session."""
    email = data.email.strip().lower()

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if user is None or not verify_password(
        data.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    request.session.clear()
    request.session["user_id"] = user.id

    return {
        "message": "Logged in successfully.",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
        },
    }


@app.post("/api/auth/logout")
def logout(request: Request):
    """End the current login session."""
    request.session.clear()
    return {"message": "Logged out successfully."}


@app.get("/api/auth/me")
def get_my_account(
    current_user: User = Depends(get_current_user),
):
    """Return the account associated with the current session."""
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
    }

@app.get("/")
def serve_landing_page():
    """Serves the main landing page directly upon startup."""
    return FileResponse(str(BASE_DIR / "landing.html"))

@app.get("/app")
def serve_app_page(
    request: Request,
    db: Session = Depends(get_db),
):
    """Serve the dashboard only to logged-in users."""
    user_id = request.session.get("user_id")

    if user_id is None:
        return RedirectResponse(
            url="/login",
            status_code=303,
        )

    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        request.session.clear()
        return RedirectResponse(
            url="/login",
            status_code=303,
        )

    return FileResponse(str(BASE_DIR / "index.html"))

@app.get("/health")
def health_check():
    """Simple health endpoint for deployment platforms."""
    return {"status": "ok"}

@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    """Silences 404 logs for browser favicon requests."""
    from fastapi import Response
    return Response(status_code=204)


# =========================================================
# ⚡ API BACKEND ENDPOINTS
# =========================================================

@app.post("/api/predict")
def calculate_pcos_risk(req: RiskAssessmentRequest):
    """
    Computes BMI and passes clinical inputs to the trained Random Forest model.
    """
    height_m = req.profile.height / 100.0
    bmi = round(req.profile.weight / (height_m ** 2), 1)

    user_data = {

    "Age": req.profile.age,

    "BMI": bmi,

    "Menstrual_Irregularity": int(req.profile.irregular_periods),

    "Testosterone_Level(ng/dL)": req.profile.testosterone,

    "Antral_Follicle_Count": req.profile.follicle_count,

    "LH": req.profile.lh,

    "FSH": req.profile.fsh,

    "Cycle_Length": req.profile.cycle_length,

    "Acne": int(req.profile.acne),

    "Hair_Growth": int(req.profile.hair_growth),

    "Hair_Loss": int(req.profile.hair_loss),

    "AMH": req.profile.amh,

    "Weight_Gain": int(req.profile.weight_gain),

    "Skin_Darkening": int(req.profile.skin_darkening),

    "Waist_Hip_Ratio": req.profile.waist_hip_ratio,

    "TSH": req.profile.tsh,

    "RBS": req.profile.rbs,

    "Fast_Food": int(req.profile.fast_food),

    "Exercise": int(req.profile.exercise),

    "Vitamin_D": req.profile.vitamin_d

}
    try:
        prediction_res = predict_pcos_risk(user_data)
        
        return {
            "risk_score": prediction_res["risk_score"],
            "bmi": bmi,
            "important_factors": prediction_res["important_factors"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def symptom_to_dict(entry: SymptomEntryDB) -> dict:
    """Convert a database symptom entry into dashboard-friendly data."""
    return {
        "id": entry.id,
        "date": entry.date,
        "period_start": entry.period_start,
        "period_end": entry.period_end,
        "pain": entry.pain,
        "acne": entry.acne,
        "mood": entry.mood,
        "energy": entry.energy,
        "weight": entry.weight,
        "sleep": entry.sleep,
        "medication": entry.medication,
        "notes": entry.notes,
        "period_duration": entry.period_duration,
        "suggestions": entry.suggestions or [],
        "created_at": (
            entry.created_at.isoformat()
            if entry.created_at else None
        ),
    }


def generate_symptom_suggestions(entry: SymptomEntry) -> list:
    """Generate the existing educational suggestions for a symptom entry."""
    suggestions = []

    if entry.pain >= 7:
        suggestions.append(
            "🩺 High pain level reported. If severe or persistent, "
            "consult a medical professional."
        )
    elif entry.pain >= 4:
        suggestions.append(
            "🩺 Moderate pelvic/abdominal pain noted. "
            "Consider discussing persistent symptoms with a healthcare professional."
        )

    if entry.sleep < 7:
        suggestions.append(
            "😴 Less than 7 hours of sleep logged. "
            "Tracking sleep may help you notice patterns."
        )

    if entry.energy <= 4:
        suggestions.append(
            "⚡ Low energy reported today. Consider noting sleep, "
            "hydration, and meals to discuss any ongoing concerns with a professional."
        )

    if entry.mood in ["Stressed", "Anxious", "Low"]:
        suggestions.append(
            "🧠 Emotional changes noticed. Relaxation strategies "
            "or talking with someone you trust may be helpful."
        )

    if entry.acne in ["Moderate", "Severe"]:
        suggestions.append(
            "🧴 You logged acne symptoms. Tracking changes over time "
            "may help you discuss them with a healthcare professional."
        )

    return suggestions


@app.get("/api/tracker")
def get_symptoms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return only symptom entries belonging to the logged-in user."""
    entries = (
        db.query(SymptomEntryDB)
        .filter(SymptomEntryDB.user_id == current_user.id)
        .order_by(SymptomEntryDB.id.asc())
        .all()
    )

    return [symptom_to_dict(entry) for entry in entries]


@app.post("/api/tracker")
def add_symptom(
    entry: SymptomEntry,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save a symptom entry linked to the logged-in user."""
    try:
        d_start = datetime.strptime(
            entry.period_start, "%Y-%m-%d"
        )
        d_end = datetime.strptime(
            entry.period_end, "%Y-%m-%d"
        )

        period_duration = max(
            1, (d_end - d_start).days + 1
        )
    except (ValueError, TypeError):
        period_duration = 1

    suggestions = generate_symptom_suggestions(entry)

    new_entry = SymptomEntryDB(
        user_id=current_user.id,
        date=datetime.now().strftime("%Y-%m-%d"),
        period_start=entry.period_start,
        period_end=entry.period_end,
        pain=entry.pain,
        acne=entry.acne,
        mood=entry.mood,
        energy=entry.energy,
        weight=entry.weight,
        sleep=entry.sleep,
        medication=entry.medication,
        notes=entry.notes,
        period_duration=period_duration,
        suggestions=suggestions,
    )

    db.add(new_entry)
    db.commit()
    db.refresh(new_entry)

    return {
        "status": "success",
        "entry": symptom_to_dict(new_entry),
    }


@app.delete("/api/tracker/{entry_id}")
def delete_symptom(
    entry_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete an entry only if it belongs to the logged-in user."""
    entry = (
        db.query(SymptomEntryDB)
        .filter(
            SymptomEntryDB.id == entry_id,
            SymptomEntryDB.user_id == current_user.id,
        )
        .first()
    )

    if entry is None:
        raise HTTPException(
            status_code=404,
            detail="Symptom entry not found."
        )

    deleted_entry = symptom_to_dict(entry)

    db.delete(entry)
    db.commit()

    return {
        "status": "success",
        "deleted": deleted_entry,
    }


@app.delete("/api/tracker")
def clear_symptoms(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Clear only the logged-in user's symptom history."""
    (
        db.query(SymptomEntryDB)
        .filter(SymptomEntryDB.user_id == current_user.id)
        .delete(synchronize_session=False)
    )

    db.commit()

    return {
        "status": "success",
        "message": "Your symptom history was cleared.",
    }


@app.post("/api/chat")
def chat_assistant(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """Provide educational PCOS information grounded in a small reviewed source library.

    Privacy: symptom tracker records are NOT queried or sent to the AI provider.
    Only the chat messages deliberately submitted by the user are sent to the AI provider.
    """
    if any(
        message.role == "user" and len(message.content) > 500
        for message in request.messages
    ):
        raise HTTPException(
            status_code=400,
            detail="Messages cannot exceed 500 characters."
        )
    if not any(
        message.role == "user"
        for message in request.messages
    ):
        raise HTTPException(
            status_code=400,
            detail="Please send a question before requesting a response."
        )
    if not client:
        raise HTTPException(
            status_code=503,
            detail="The AI assistant is temporarily unavailable. Please try again later."
        )

    # Import locally so the rest of the app can still start if this module is missing;
    # fail clearly at request time rather than silently running ungrounded.
    try:
        from pcos_knowledge_base import retrieve_knowledge
        latest_user_message = next(
            message.content
            for message in reversed(request.messages)
            if message.role == "user"
        )
        retrieved = retrieve_knowledge(latest_user_message, limit=4)
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="The educational knowledge library is unavailable. Please try again later."
        )

    if not retrieved:
        source_context = (
            "No directly relevant excerpt was found in the reviewed source library. "
            "Do not invent citations or present unsupported clinical specifics. "
            "Give only cautious general educational guidance and recommend an appropriate clinician for personal decisions."
        )
        sources = []
    else:
        source_blocks = []
        sources_by_id = {}
        for item in retrieved:
            source_id = item["source_id"]
            source_blocks.append(
                f"[{source_id}] {item['title']}\n"
                f"Reviewed excerpt: {item['excerpt']}"
            )
            sources_by_id[source_id] = {
                "source_id": source_id,
                "title": item["title"],
                "url": item["url"],
            }
        source_context = "\n\n".join(source_blocks)
        sources = list(sources_by_id.values())

    system_prompt = {
        "role": "system",
        "content": (
            "You are PCOS Compass, an educational health-information assistant. "
            "You are not a clinician and do not provide diagnosis, individualized treatment, or emergency care.\n\n"
            "SOURCE-GROUNDING RULES:\n"
            "1. Use the reviewed excerpts below as your primary evidence for PCOS-specific claims.\n"
            "2. Cite relevant statements using the exact source IDs in square brackets, such as [S1]. "
            "Never invent a source ID or citation.\n"
            "3. If the excerpts do not answer the question, say that the reviewed library does not cover it; "
            "do not pretend that you checked a guideline or medical record.\n"
            "4. Distinguish established guidance from uncertainty. Do not invent statistics, lab cutoffs, "
            "medication doses, or treatment instructions.\n\n"
            "HEALTH AND SAFETY RULES:\n"
            "5. Never diagnose PCOS or say that the user definitely has or does not have it.\n"
            "6. Be especially careful with adolescents: explain that puberty can affect cycles and symptoms; "
            "do not apply adult diagnostic criteria to adolescents. The reviewed adolescent guidance says "
            "adolescent diagnosis requires both menstrual irregularity (defined by time since first period) "
            "and clinical/biochemical hyperandrogenism after considering other causes; ultrasound appearance "
            "and AMH should not be used to diagnose PCOS in adolescents.\n"
            "7. Do not recommend starting, stopping, or changing medication or supplements. Explain concepts "
            "at a high level and suggest discussing personal decisions with a qualified healthcare professional.\n"
            "8. Use respectful, non-stigmatizing language. Do not shame bodies, weight, food, or symptoms. "
            "Do not prescribe restrictive diets or intense exercise.\n"
            "9. For urgent or severe symptoms, advise the user to tell a trusted adult and seek prompt medical help; "
            "if they may be in immediate danger, contact local emergency services.\n"
            "10. Do not ask for identifying information. Remind users not to share names, addresses, school details, "
            "or other identifying information in chat.\n\n"
            "RESPONSE STYLE:\n"
            "11. Use clear, age-appropriate language. Start with a direct answer, then explain briefly.\n"
            "12. When useful, suggest questions the user could ask a healthcare professional.\n"
            "13. Keep answers concise but complete. Include a short educational-information disclaimer when the "
            "question involves personal symptoms, diagnosis, or treatment.\n\n"
            "REVIEWED KNOWLEDGE EXCERPTS:\n"
            f"{source_context}"
        )
    }

    # The validated schema excludes system/developer roles. Keep only a short recent window.
    conversation = [message.model_dump() for message in request.messages[-10:]]
    full_messages = [system_prompt] + conversation

    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=full_messages,
            temperature=0.2,
            max_completion_tokens=800,
        )
        reply = response.choices[0].message.content or (
            "I couldn't generate a response. Please try rephrasing your question."
        )
        return {
            "reply": reply,
            "sources": sources,
            "privacy": "Only the messages you send in this chat are shared with the AI provider. Your symptom-tracker entries are not automatically included.",
        }
    except Exception:
        # Avoid returning provider exception details or request content to the browser.
        raise HTTPException(
            status_code=502,
            detail="The AI service could not complete your request. Please try again later."
        )


# =========================================================
# 🏁 SCRIPT EXECUTION & AUTO-BROWSER LAUNCH
# =========================================================

def open_browser():
    """Opens the landing page in a local browser when running locally."""
    if os.getenv("RENDER") or os.getenv("PORT"):
        return
    webbrowser.open_new("http://127.0.0.1:8000/")

if __name__ == "__main__":
    import uvicorn

    # Schedule browser launch after server initialization for local runs
    threading.Timer(1.2, open_browser).start()

    # Run Uvicorn ASGI server with Render-friendly host/port settings
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port, reload=False)