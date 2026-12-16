"""Synthetic demo data (made-up students and notes only; no real personal information).

Demo students get random unusable passwords, so they cannot be logged into.
"""

import secrets

from data.models import NoteFields
from data.repository import DuplicateEmailError, Repository

DEMO_STUDENTS = (
    ("Demo Student One", "demo.one@my.cspc.edu.ph", "BS Computer Science", "1st Year"),
    ("Demo Student Two", "demo.two@my.cspc.edu.ph", "BS Information Technology", "2nd Year"),
    ("Demo Student Three", "demo.three@my.cspc.edu.ph", "BS Computer Science", "3rd Year"),
)

REFERENCES = (
    (
        "Programming",
        "Python Basics Reference",
        "Python is a high-level programming language. A variable stores a value and is created "
        "by assignment. Common data types are integers, floats, strings, lists, tuples, "
        "dictionaries and sets. A function is defined with the def keyword and returns a value "
        "with return. Control flow uses if, elif and else statements, while loops and for loops "
        "that iterate over sequences. Lists are mutable while tuples are immutable.",
    ),
    (
        "Database",
        "SQL Fundamentals Reference",
        "A relational database stores data in tables made of rows and columns. SQL is the "
        "language used to query it. SELECT reads rows, INSERT adds rows, UPDATE changes rows "
        "and DELETE removes rows. A primary key uniquely identifies a row and a foreign key links "
        "a row to a row in another table. A JOIN combines rows from two tables, and GROUP BY "
        "summarizes rows with aggregate functions such as COUNT and SUM.",
    ),
    (
        "Networking",
        "Network Fundamentals Reference",
        "A computer network connects devices so they can share data. The OSI model describes "
        "seven layers: physical, data link, network, transport, session, presentation and "
        "application. IP addresses identify hosts on a network and routers forward packets "
        "between networks. TCP provides reliable ordered delivery while UDP is faster but does "
        "not guarantee delivery. DNS translates domain names into IP addresses.",
    ),
)

# (owner index, fields, final status)
NOTES = (
    (
        0,
        NoteFields(
            "Python Programming Reviewer",
            "Programming",
            "Python Basics",
            "BSCS",
            "1st Year",
            "Summary of variables, data types, functions and loops.",
            "Python variables store values and are created by assignment.\n"
            "- Data types: integers, floats, strings, lists, tuples, dictionaries and sets.\n"
            "- A function is defined with def and returns a value with return.\n"
            "- Control flow uses if, elif, else, while loops and for loops over sequences.\n"
            "Lists are mutable, but tuples are immutable, so a tuple cannot be changed after it "
            "is created. Dictionaries map keys to values and sets keep unique items only.",
        ),
        "Approved",
    ),
    (
        1,
        NoteFields(
            "Database Management Notes",
            "Database",
            "SQL Fundamentals",
            "BSIT",
            "2nd Year",
            "Core SQL commands and keys.",
            "A relational database stores data in tables with rows and columns.\n"
            "1. SELECT reads rows, INSERT adds rows, UPDATE changes rows, DELETE removes rows.\n"
            "2. A primary key uniquely identifies a row.\n"
            "3. A foreign key links a row to a row in another table.\n"
            "A JOIN combines two tables and GROUP BY summarizes rows using COUNT and SUM.",
        ),
        "Approved",
    ),
    (
        2,
        NoteFields(
            "Computer Networks Reviewer",
            "Networking",
            "Network Fundamentals",
            "BSCS",
            "3rd Year",
            "OSI layers and basic protocols.",
            "The OSI model has seven layers from physical up to application.\n"
            "- IP addresses identify hosts and routers forward packets.\n"
            "- TCP gives reliable delivery; UDP is faster without guarantees.\n"
            "- DNS translates domain names into IP addresses.",
        ),
        "Pending",
    ),
    (
        0,
        NoteFields(
            "Data Structures Notes",
            "Data Structures",
            "Linked Lists",
            "BSCS",
            "2nd Year",
            "Draft about linked lists.",
            "A linked list is made of nodes. Each node holds a value and a pointer to the next node.",
            "",
        ),
        "Pending",
    ),
    (
        1,
        NoteFields(
            "Quick Python Tips",
            "Programming",
            "Python Basics",
            "BSIT",
            "1st Year",
            "Short tips.",
            "Use print to show a value. Use a loop to repeat work many times today.",
            "",
        ),
        "Draft",
    ),
)


def seed_demo_data(repo: Repository) -> bool:
    """Insert the demo students, notes and references. Returns False if already loaded."""
    owner_ids: list[int] = []
    for name, email, course, year in DEMO_STUDENTS:
        # Demo accounts get a random hash nobody knows, so they can never be logged into.
        password_hash, salt = secrets.token_hex(32), secrets.token_hex(16)
        try:
            owner_ids.append(repo.create_user(name, email, password_hash, salt, course, year))
        except DuplicateEmailError:
            return False
    for subject, title, body in REFERENCES:
        repo.add_reference(subject, title, body)
    for owner_index, fields, status in NOTES:
        note_id = repo.add_note(owner_ids[owner_index], fields)
        if status == "Approved":
            repo.change_note_status(
                note_id,
                status,
                "",
                80.0,
                15,
                ledger_delta=15,
                ledger_reason=f"Approved: {fields.title}",
            )
        elif status != "Draft":
            repo.change_note_status(note_id, status, "", None, 0)
    repo.log_activity(None, "Demo data loaded", f"{len(owner_ids)} students, {len(NOTES)} notes")
    return True
