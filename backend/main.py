"""
main.py
ReviewIQ — FastAPI backend
"""

import hashlib
import hmac
import json
import os
from contextlib import asynccontextmanager
from typing import Optional

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from analyzer import analyze_pr, ReviewResult
from ast_parser import parse_file, summarize_for_prompt
from blast_radius import BlastRadiusEngine
from backend.comment_poster import post_review
from backend.diff_fetcher import fetch_pr_data, fetch_repo_sample
from backend.memory_store import index_file, query_similar, get_stats
from backend.slack_notifier import send_review_notification


# Store
review_store: dict[str, dict] = {}
blast_engine = BlastRadiusEngine()


# Lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("[ReviewIQ] Server starting up...")
    yield
    print("[ReviewIQ] Server shutting down.")


app = FastAPI(title="ReviewIQ", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# GitHub signature verification
def verify_github_signature(payload: bytes, signature: str) -> bool:
    secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    if not secret:
        return True
    expected = "sha256=" + hmac.new(
        secret.encode(), payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


# Pipeline
async def run_review_pipeline(repo_full_name: str, pr_number: int):
    review_key = f"{repo_full_name}#{pr_number}"
    review_store[review_key] = {"status": "analyzing"}

    pr_data = fetch_pr_data(repo_full_name, pr_number)
    if not pr_data:
        review_store[review_key] = {"status": "error"}
        return

    stats = get_stats(repo_full_name)
    if stats["indexed_chunks"] == 0:
        sample = fetch_repo_sample(repo_full_name)
        for path, content in sample.items():
            index_file(repo_full_name, path, content)
        blast_engine.build_from_repo_files(sample)

    structures = [
        parse_file(path, content)
        for path, content in pr_data.file_contents.items()
    ]
    ast_summary = summarize_for_prompt(structures)

    patterns = query_similar(
        f"{pr_data.title} {' '.join(pr_data.changed_files)}",
        repo_full_name,
        n_results=3,
    )

    blast = blast_engine.get_impact(pr_data.changed_files)

    result: ReviewResult = analyze_pr(
        diff=pr_data.diff_text,
        ast_summary=ast_summary,
        codebase_patterns=patterns,
        blast_radius=blast,
        pr_title=pr_data.title,
        pr_number=pr_number,
    )

    post_review(repo_full_name, pr_number, result)

    send_review_notification(
        pr_title=pr_data.title,
        pr_number=pr_number,
        pr_url=pr_data.url,
        repo=repo_full_name,
        author=pr_data.author,
        issues=result.issues,
        summary=result.summary,
        merge_recommendation=result.merge_recommendation,
        estimated_fix_minutes=result.estimated_fix_minutes,
    )

    review_store[review_key] = {
        "status": "complete",
        "issues": [i.__dict__ for i in result.issues],
        "summary": result.summary,
    }


# Routes
@app.get("/")
async def root():
    return {"message": "ReviewIQ is running"}


@app.post("/webhook/github")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    payload = await request.body()
    signature = request.headers.get("X-Hub-Signature-256", "")

    if not verify_github_signature(payload, signature):
        raise HTTPException(status_code=401)

    data = json.loads(payload)
    event = request.headers.get("X-GitHub-Event", "")

    if event == "pull_request":
        repo = data["repository"]["full_name"]
        pr_number = data["pull_request"]["number"]

        background_tasks.add_task(run_review_pipeline, repo, pr_number)
        return {"message": "Review started"}

    return {"message": "ignored"}


@app.get("/api/reviews")
async def get_reviews():
    return list(review_store.values())


class ManualReviewRequest(BaseModel):
    repo: str
    pr_number: int


@app.post("/api/reviews/trigger")
async def trigger_review(body: ManualReviewRequest, background_tasks: BackgroundTasks):
    background_tasks.add_task(run_review_pipeline, body.repo, body.pr_number)
    return {"message": "Triggered"}


# ✅ FIXED RUN
if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)