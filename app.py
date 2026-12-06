import os
import re
import io
import json
import html
from urllib.parse import urlparse, parse_qs

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from openai import OpenAI

load_dotenv()

app = FastAPI(title="NOTES SE PADHO")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def get_client():
    base_url = os.getenv("AI_BASE_URL", "http://localhost:11434/v1")
    api_key = os.getenv("AI_API_KEY", "ollama")

    return OpenAI(
        base_url=base_url,
        api_key=api_key
    )
def extract_video_id(raw_url: str) -> str:
    raw_url = (raw_url or "").strip()
    if not raw_url:
        raise ValueError("YouTube link paste karein.")
    if not raw_url.startswith(("http://", "https://")):
        raw_url = "https://" + raw_url

    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower()
    video_id = None

    if host in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif host in {
        "youtube.com", "www.youtube.com", "m.youtube.com",
        "music.youtube.com"
    }:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        else:
            match = re.match(
                r"^/(?:shorts|embed|live|v)/([A-Za-z0-9_-]{11})(?:/|$)",
                parsed.path
            )
            if match:
                video_id = match.group(1)

    if not video_id or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Valid YouTube video URL nahi mila.")
    return video_id


def fetch_transcript(video_id: str, language: str) -> str:
    from youtube_transcript_api import YouTubeTranscriptApi
    langs = ["hi", "en"] if language == "Hindi" else ["en", "hi"]
    transcript = YouTubeTranscriptApi().fetch(video_id, languages=langs)
    return " ".join(
        item.text for item in transcript if getattr(item, "text", None)
    ).strip()


class GenerateRequest(BaseModel):
    mode: str = "chapter"
    video_url: str = ""
    transcript: str = ""
    topic: str = ""
    board: str = "Bihar Board (BSEB)"
    medium: str = "English Medium"
    klass: str = "12"
    subject: str = "Physics"
    book: str = ""
    language: str = "Hinglish"
    style: str = "complete"


class ChapterRequest(BaseModel):
    klass: str
    board: str
    subject: str
    medium: str = "English Medium"


class PDFRequest(BaseModel):
    notes: str
    title: str = "Study Notes"


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )



BSEB_CLASS12_CHAPTERS = {
    "english": {
        "book": "Rainbow Part-II",
        "chapters": [
            "Indian Civilization and Culture",
            "Bharat is My Home",
            "A Pinch of Snuff",
            "I Have a Dream",
            "Ideas That Have Helped Mankind",
            "The Artist",
            "A Child Is Born",
            "How Free Is the Press",
            "The Earth",
            "India Through a Traveller's Eyes",
            "A Marriage Proposal",
            "Sweetest Love I Do Not Goe",
            "Song of Myself",
            "Now the Leaves Are Falling Fast",
            "Ode to Autumn",
            "An Epitaph",
            "The Soldier",
            "Macavity: The Mystery Cat",
            "Fire-Hymn",
            "Snake",
            "My Grandmother's House"
        ]
    },
    "hindi": {
        "book": "दिगंत भाग-2",
        "chapters": [
            "बातचीत",
            "उसने कहा था",
            "संपूर्ण क्रांति",
            "अर्द्धनारीश्वर",
            "रोज",
            "एक लेख और एक पत्र",
            "ओ सदानीरा",
            "सिपाही की माँ",
            "प्रगीत और समाज",
            "जूठन",
            "हँसते हुए मेरा अकेलापन",
            "तिरिछ",
            "शिक्षा",
            "कड़बक",
            "सूरदास के पद",
            "तुलसीदास के पद",
            "छप्पय",
            "कवित्त",
            "तुमुल कोलाहल कलह में",
            "पुत्र वियोग",
            "उषा",
            "जन-जन का चेहरा एक",
            "अधिनायक",
            "प्यारे नन्हें बेटे को",
            "हार-जीत",
            "गाँव का घर"
        ]
    }
}


@app.post("/api/chapters")
async def suggest_chapters(data: ChapterRequest):
    try:
        board = (data.board or "").strip().lower()
        klass = (data.klass or "").strip()
        subject = (data.subject or "").strip().lower()

        # Existing Bihar Board Class 12 Hindi and English database
        if "bihar" in board and klass == "12":
            if subject in BSEB_CLASS12_CHAPTERS:
                entry = BSEB_CLASS12_CHAPTERS[subject]
                return {
                    "chapters": entry["chapters"],
                    "book": entry["book"],
                    "board": data.board,
                    "klass": "12",
                    "subject": data.subject,
                    "notice": "Chapter list loaded from the existing textbook database."
                }

        # Do not show AI guesses as verified textbook chapters.
        return {
            "chapters": [],
            "board": data.board,
            "klass": data.klass,
            "subject": data.subject,
            "notice": "Verified chapter list is not available yet for this selection. Please check back after the syllabus database is updated."
        }

    except Exception as exc:
        return JSONResponse(
            {
                "error": "Chapter list load nahi ho saki.",
                "detail": str(exc)[:300]
            },
            status_code=500
        )



@app.post("/api/generate")
def generate(data: GenerateRequest):
    try:
        transcript = (data.transcript or "").strip()
        video_id = None
        source_label = data.topic.strip()

        if data.mode == "video":
            video_id = extract_video_id(data.video_url)
            source_label = source_label or f"YouTube video {video_id}"

            if not transcript:
                try:
                    transcript = fetch_transcript(
                        video_id, data.language
                    )
                except Exception as exc:
                    return JSONResponse({
                        "error": "YouTube transcript nahi mil saka.",
                        "detail": "Transcript copy karke box mein paste karein.",
                        "technical": str(exc)[:300]
                    }, status_code=422)

            if len(transcript) < 40:
                return JSONResponse({
                    "error": "Transcript bahut chhota hai."
                }, status_code=422)

            transcript = transcript[:24000]

        elif not data.topic.strip():
            return JSONResponse(
                {"error": "Chapter ya topic select karein."},
                status_code=422
            )

        client = get_client().with_options(timeout=300.0)
        model = os.getenv("AI_MODEL", "qwen2.5:3b")

        if data.style == "complete":
            length_instruction = """
Create comprehensive, beginner-friendly notes of approximately
2000-2800 words. Explain every important concept step by step.
Do not use short bullets as a substitute for explanations.
"""
            max_tokens = 6000
        else:
            length_instruction = """
Create focused Quick Revision notes of approximately
700-1000 words. Cover exactly 10 most important topics.
Keep explanations short, clear and exam-oriented.
"""
            max_tokens = 3000

        lang = {
            "Hinglish": "Simple natural Hinglish in Roman script.",
            "Hindi": "Simple Hindi in Devanagari.",
            "English": "Simple, clear English."
        }.get(data.language, "Simple Hinglish.")

        if data.mode == "video":
            source_instruction = f"""
Use the transcript as your primary source.
Do not claim to have watched video visuals.
Clarify difficult concepts where useful.

TRANSCRIPT:
{transcript}
"""
        else:
            source_instruction = """
Create accurate, syllabus-aligned educational notes.
Explain concepts from beginner level.
Do not invent board predictions or page numbers.
"""

        prompt = f"""
You are an expert Indian school teacher and textbook-level subject specialist.

BOARD: {data.board}
CLASS: {data.klass}
SUBJECT: {data.subject}
MEDIUM: {data.medium}
CHAPTER: {source_label}
LANGUAGE: {lang}

{length_instruction}

IMPORTANT TEACHING RULES:
1. Assume the student is learning the chapter from the basics.
2. Explain every important concept step by step in simple language.
3. Explain WHY and HOW, not only WHAT.
4. Define difficult words immediately.
5. Use practical examples wherever useful.
6. Never repeat the same explanation just to increase length.
7. Use accurate syllabus-level information.
8. Never invent textbook facts, reactions, formulas or exam predictions.

FORMULAS AND MATHEMATICS:
- Write mathematical expressions using LaTeX.
- Use \\( ... \\) for inline formulas.
- Use \\[ ... \\] for separate equations.
- Explain every symbol, variable and SI unit.
- Explain when and how each formula is used.
- Include derivations wherever relevant.
- For chemical reactions, use correct chemical notation.
- Include one solved numerical example wherever relevant.

REQUIRED NOTES STRUCTURE:

1. Chapter Introduction
Explain what the chapter is about and why it matters.

2. Learning Objectives
List the important things the student should understand.

3. Important Definitions
Give clear definitions with simple explanations and examples.

4. Detailed Concept Explanations
Explain every important topic and subtopic step by step.
Include examples and comparisons wherever helpful.

5. Important Formulas, Laws and Reactions
Explain formulas, symbols, units, conditions and applications.

6. Solved Examples
Show question, given information, formula, substitution,
calculation and final answer wherever relevant.

7. Important Exam Points
Include important facts and concepts for revision.

8. Common Mistakes
Explain common student mistakes and how to avoid them.

9. Multiple Choice Questions
Create exactly 10 MCQs.
Each MCQ must have four options (A, B, C, D).
Give the correct answer and a short explanation.

10. Subjective Questions
Create exactly 10 questions.
Include a balanced mixture of short-answer and long-answer questions.
Provide clear, exam-ready model answers for all questions.

11. Quick Revision
Give exactly 10 most important topics from this chapter.
Each topic should have a short, meaningful explanation.

12. Final Chapter Summary
Summarize the most important concepts for the exam.

MODE INSTRUCTIONS:
{length_instruction}

For Complete Notes, explain topics thoroughly.
For Quick Revision, keep the content concise and prioritize
the 10 most important topics. Still include the question sections.

FORMATTING:
- Use proper Markdown headings.
- Use bullet points for lists.
- Bold important terms.
- Keep paragraphs readable.
- Do not write unnecessary filler.
- Do not skip relevant concepts.

SOURCE INSTRUCTIONS:
{source_instruction}

Return only the Markdown notes.
"""

        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a helpful Indian school teacher. "
                        "Create accurate, simple and exam-focused notes."
                    )
                },
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=max_tokens
        )

        notes = response.choices[0].message.content or ""

        if not notes.strip():
            return JSONResponse({
                "error": "AI ne empty notes return kiye. Dobara try karein."
            }, status_code=502)

        return {
            "notes": notes,
            "source": source_label,
            "video_id": video_id,
            "model": model
        }

    except ValueError as exc:
        return JSONResponse(
            {"error": str(exc)},
            status_code=400
        )

    except Exception as exc:
        return JSONResponse({
            "error": "Notes generate nahi ho paaye.",
            "detail": str(exc)[:500]
        }, status_code=500)

def find_pdf_font():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = [
        (r"C:\Windows\Fonts\Nirmala.ttf", "StudyFont"),
        (r"C:\Windows\Fonts\NirmalaUI.ttf", "StudyFont"),
        (r"C:\Windows\Fonts\arial.ttf", "StudyFont"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "StudyFont")
    ]

    for path, name in candidates:
        if os.path.exists(path):
            try:
                pdfmetrics.registerFont(TTFont(name, path))
                return name
            except Exception:
                pass

    return "Helvetica"


@app.post("/api/pdf")
async def download_pdf(data: PDFRequest):
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT, TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, HRFlowable
        )
        from reportlab.pdfbase.pdfmetrics import stringWidth

        buffer = io.BytesIO()
        font_name = find_pdf_font()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=20 * mm,
            bottomMargin=18 * mm,
            title=data.title[:100]
        )

        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "StudyTitle",
            parent=styles["Title"],
            fontName=font_name,
            fontSize=21,
            leading=27,
            textColor=colors.HexColor("#D96B27"),
            alignment=TA_LEFT,
            spaceAfter=12
        )

        heading_style = ParagraphStyle(
            "StudyHeading",
            parent=styles["Heading2"],
            fontName=font_name,
            fontSize=14,
            leading=19,
            textColor=colors.HexColor("#C45C20"),
            spaceBefore=12,
            spaceAfter=7
        )

        subheading_style = ParagraphStyle(
            "StudySubHeading",
            parent=styles["Heading3"],
            fontName=font_name,
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#70401F"),
            spaceBefore=9,
            spaceAfter=5
        )

        body_style = ParagraphStyle(
            "StudyBody",
            parent=styles["BodyText"],
            fontName=font_name,
            fontSize=9.5,
            leading=15,
            textColor=colors.HexColor("#292522"),
            spaceAfter=6
        )

        story = [
            Paragraph(html.escape(data.title[:150]), title_style),
            HRFlowable(
                width="100%",
                thickness=1.2,
                color=colors.HexColor("#F19A5B"),
                spaceAfter=14
            )
        ]

        for raw_line in data.notes.splitlines():
            line = raw_line.strip()

            if not line:
                story.append(Spacer(1, 3))
                continue

            if line.startswith("# "):
                story.append(Paragraph(
                    html.escape(line[2:]), title_style
                ))
                continue

            if line.startswith("## "):
                story.append(Paragraph(
                    html.escape(line[3:]), heading_style
                ))
                continue

            if line.startswith("### "):
                story.append(Paragraph(
                    html.escape(line[4:]), subheading_style
                ))
                continue

            line = html.escape(line)

            line = re.sub(
                r"\*\*(.+?)\*\*",
                r"<b>\1</b>",
                line
            )
            line = re.sub(
                r"\*(.+?)\*",
                r"<i>\1</i>",
                line
            )

            if line.startswith(("- ", "* ", "• ")):
                line = "&#8226;&nbsp;&nbsp;" + line[2:]

            if re.match(r"^\d+\.\s", line):
                line = line.replace(". ", ".&nbsp;&nbsp;", 1)

            story.append(Paragraph(line, body_style))

        def add_page(canvas, document):
            canvas.saveState()
            canvas.setStrokeColor(colors.HexColor("#F2B17E"))
            canvas.line(18 * mm, 13 * mm, 192 * mm, 13 * mm)
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.HexColor("#8B7567"))
            canvas.drawString(18 * mm, 8 * mm, "NOTES SE PADHO")
            canvas.drawRightString(
                192 * mm, 8 * mm, f"Page {document.page}"
            )
            canvas.restoreState()

        doc.build(
            story,
            onFirstPage=add_page,
            onLaterPages=add_page
        )

        buffer.seek(0)
        filename = re.sub(
            r"[^A-Za-z0-9_-]+", "_", data.title
        ).strip("_")[:60] or "study_notes"

        return StreamingResponse(
            buffer,
            media_type="application/pdf",
            headers={
                "Content-Disposition":
                f'attachment; filename="{filename}.pdf"'
            }
        )

    except ImportError:
        return JSONResponse(
            {
                "error": "PDF library missing hai.",
                "detail": "Run: python -m pip install reportlab"
            },
            status_code=500
        )
    except Exception as exc:
        return JSONResponse(
            {
                "error": "PDF create nahi ho saka.",
                "detail": str(exc)[:500]
            },
            status_code=500
        )
