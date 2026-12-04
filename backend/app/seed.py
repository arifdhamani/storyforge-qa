"""Demo data so a fresh install has something to look at."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project, Story

STORIES = [
    {
        "key": "PAY-142",
        "title": "Send an Interac e-Transfer to a saved contact",
        "priority": "High",
        "description": "As a personal banking customer I want to send money to a saved contact from the "
                       "transfer page so that I can pay people without visiting a branch.",
        "acceptance_criteria": (
            "AC1: Given a signed-in customer with a chequing account When they send an e-Transfer to a "
            "saved contact Then the money leaves their account and a confirmation number is shown\n"
            "AC2: Transfers must be between $0.01 and $3,000.00 per transaction\n"
            "AC3: The recipient email field is required and must be a valid email address\n"
            "AC4: If the customer has insufficient funds, show an error message and do not send the transfer\n"
            "AC5: The security answer must be at least 6 characters"
        ),
    },
    {
        "key": "ONB-77",
        "title": "Lock online banking after repeated failed sign-ins",
        "priority": "High",
        "description": "As the bank, we want to slow down password guessing without locking out real customers "
                       "who mistype once.",
        "acceptance_criteria": (
            "1. After 3 failed sign-in attempts the profile is locked\n"
            "2. A locked customer sees a message with the support phone number\n"
            "3. A successful sign-in resets the failed attempt counter\n"
            "4. The error message is the same for a wrong password and an unknown username"
        ),
    },
    {
        "key": "WEB-310",
        "title": "Newsletter signup in the site footer",
        "priority": "Low",
        "description": "Marketing wants to grow the mailing list from the global footer.",
        "acceptance_criteria": (
            "- The email field is required\n"
            "- Show an error message for an invalid email format\n"
            "- Name can be up to 50 characters\n"
            "- A confirmation message appears after subscribing"
        ),
    },
]


def seed_demo(db: Session) -> None:
    if db.scalars(select(Project).limit(1)).first():
        return
    project = Project(name="Digital Banking", jira_key="PAY")
    project.stories = [Story(**s) for s in STORIES]
    db.add(project)
    db.commit()
