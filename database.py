
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

DB_PATH = Path(__file__).parent / "civicresolve.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            complaint_id TEXT PRIMARY KEY,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT DEFAULT 'Submitted',
            category TEXT,
            priority_score INTEGER,
            priority_level TEXT,
            department TEXT,
            ai_summary TEXT,
            action_plan TEXT,
            approval_status TEXT DEFAULT 'Not Generated',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add image_path to existing databases if necessary
    cursor.execute("PRAGMA table_info(complaints)")
    columns = [column["name"] for column in cursor.fetchall()]

    if "image_path" not in columns:
        cursor.execute(
            "ALTER TABLE complaints ADD COLUMN image_path TEXT"
        )

   # Additional AI analysis columns
    new_columns = {
        "ai_reasoning": "TEXT",
        "image_observation": "TEXT",
        "ai_confidence": "REAL",
        "is_valid": "INTEGER",
        "agent_logs": "TEXT"
    }

    for column_name, column_type in new_columns.items():

        if column_name not in columns:

            cursor.execute(
                f"ALTER TABLE complaints ADD COLUMN "
                f"{column_name} {column_type}"
            )

    # Department work orders
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS work_orders (
            work_order_id TEXT PRIMARY KEY,
            complaint_id TEXT NOT NULL UNIQUE,
            department TEXT NOT NULL,
            action_plan TEXT,
            status TEXT DEFAULT 'Assigned',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (complaint_id)
                REFERENCES complaints(complaint_id)
        )
    """)

    # Administrative audit trail
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admin_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            remarks TEXT,
            work_order_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()


def add_complaint(
    complaint_id,
    description,
    location,
    category,
    image_path=None
):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO complaints (
            complaint_id,
            description,
            location,
            category,
            image_path,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        complaint_id,
        description,
        location,
        category,
        image_path,
        "Submitted"
    ))

    conn.commit()
    conn.close()


def get_complaint_count():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM complaints")
    count = cursor.fetchone()[0]

    conn.close()
    return count


def get_recent_complaints(limit=10):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT complaint_id, description, location,
               category, status, created_at
        FROM complaints
        ORDER BY created_at DESC
        LIMIT ?
    """, (limit,))

    complaints = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return complaints


def get_complaint(complaint_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM complaints
        WHERE complaint_id = ?
    """, (complaint_id,))

    complaint = cursor.fetchone()

    conn.close()

    return dict(complaint) if complaint else None


def update_analysis(complaint_id, analysis):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE complaints
        SET
            category = ?,
            priority_score = ?,
            priority_level = ?,
            department = ?,
            ai_summary = ?,
            action_plan = ?,
            ai_reasoning = ?,
            image_observation = ?,
            ai_confidence = ?,
            is_valid = ?,
            agent_logs = ?,
            status = ?,
            approval_status = ?
        WHERE complaint_id = ?
    """, (
        analysis.get("category"),
        analysis.get("priority_score"),
        analysis.get("priority_level"),
        analysis.get("department"),
        analysis.get("ai_summary"),
        analysis.get("action_plan"),
        analysis.get("reason"),
        analysis.get("image_observation"),
        analysis.get("confidence"),
        int(analysis.get("is_valid", False)),
        json.dumps(analysis.get("agent_logs", [])),
        "AI Analyzed",
        (
            "Pending Human Review"
            if analysis.get("is_valid")
            else "Needs Clarification"
        ),
        complaint_id
    ))

    conn.commit()
    conn.close()

def admin_decide_complaint(
    complaint_id,
    decision,
    remarks=""
):
    """
    Admin decisions:
    APPROVE
    REJECT
    CLARIFICATION
    """

    decision = decision.upper().strip()

    if decision not in (
        "APPROVE",
        "REJECT",
        "CLARIFICATION"
    ):
        raise ValueError("Invalid admin decision")

    conn = get_connection()
    cursor = conn.cursor()

    try:
        conn.execute("BEGIN IMMEDIATE")

        cursor.execute("""
            SELECT *
            FROM complaints
            WHERE complaint_id = ?
        """, (complaint_id,))

        complaint = cursor.fetchone()

        if not complaint:
            raise ValueError("Complaint not found")

        if not complaint["ai_summary"]:
            raise ValueError(
                "Analyze the complaint before admin review."
            )

        work_order_id = None

        if decision == "APPROVE":

            cursor.execute("""
                SELECT work_order_id
                FROM work_orders
                WHERE complaint_id = ?
            """, (complaint_id,))

            existing = cursor.fetchone()

            if existing:
                work_order_id = existing["work_order_id"]

            else:
                work_order_id = (
                    "WO-" + uuid4().hex[:10].upper()
                )

                cursor.execute("""
                    INSERT INTO work_orders (
                        work_order_id,
                        complaint_id,
                        department,
                        action_plan,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    work_order_id,
                    complaint_id,
                    complaint["department"]
                    or "General Civic Administration",
                    complaint["action_plan"]
                    or "Inspect and assess the complaint.",
                    "Assigned"
                ))

            approval_status = "Approved"
            complaint_status = "Work Order Created"

        elif decision == "REJECT":

            approval_status = "Rejected"
            complaint_status = "Rejected"

        else:

            approval_status = "Needs Clarification"
            complaint_status = "Needs Clarification"

        cursor.execute("""
            UPDATE complaints
            SET
                approval_status = ?,
                status = ?
            WHERE complaint_id = ?
        """, (
            approval_status,
            complaint_status,
            complaint_id
        ))

        cursor.execute("""
            INSERT INTO admin_audit_log (
                complaint_id,
                decision,
                remarks,
                work_order_id
            )
            VALUES (?, ?, ?, ?)
        """, (
            complaint_id,
            decision,
            remarks,
            work_order_id
        ))

        conn.commit()

        return work_order_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

def get_all_work_orders():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            w.*,
            c.description,
            c.location,
            c.priority_level
        FROM work_orders w
        JOIN complaints c
            ON w.complaint_id = c.complaint_id
        ORDER BY w.created_at DESC
    """)

    rows = [
        dict(row)
        for row in cursor.fetchall()
    ]

    conn.close()

    return rows

def update_work_order_status(
    work_order_id,
    new_status
):

    allowed_statuses = [
        "Assigned",
        "In Progress",
        "Resolved"
    ]

    if new_status not in allowed_statuses:
        raise ValueError("Invalid work order status")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE work_orders
        SET
            status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE work_order_id = ?
    """, (
        new_status,
        work_order_id
    ))

    if cursor.rowcount == 0:
        conn.close()
        raise ValueError("Work order not found")

    cursor.execute("""
        SELECT complaint_id
        FROM work_orders
        WHERE work_order_id = ?
    """, (work_order_id,))

    complaint = cursor.fetchone()

    if complaint:

        complaint_status = (
            "Resolved"
            if new_status == "Resolved"
            else new_status
        )

        cursor.execute("""
            UPDATE complaints
            SET status = ?
            WHERE complaint_id = ?
        """, (
            complaint_status,
            complaint["complaint_id"]
        ))

    conn.commit()
    conn.close()

def get_admin_analytics():

    conn = get_connection()
    cursor = conn.cursor()

    # Complaints by category
    cursor.execute("""
        SELECT
            COALESCE(category, 'Unclassified') AS label,
            COUNT(*) AS total
        FROM complaints
        GROUP BY COALESCE(category, 'Unclassified')
        ORDER BY total DESC
    """)

    categories = {
        row["label"]: row["total"]
        for row in cursor.fetchall()
    }

    # Complaints by priority
    cursor.execute("""
        SELECT
            COALESCE(priority_level, 'Not Analyzed') AS label,
            COUNT(*) AS total
        FROM complaints
        GROUP BY COALESCE(priority_level, 'Not Analyzed')
    """)

    priorities = {
        row["label"]: row["total"]
        for row in cursor.fetchall()
    }

    # Work orders by department
    cursor.execute("""
        SELECT
            COALESCE(department, 'Unassigned') AS label,
            COUNT(*) AS total
        FROM work_orders
        GROUP BY COALESCE(department, 'Unassigned')
        ORDER BY total DESC
    """)

    departments = {
        row["label"]: row["total"]
        for row in cursor.fetchall()
    }

    # Work orders by status
    cursor.execute("""
        SELECT
            COALESCE(status, 'Unknown') AS label,
            COUNT(*) AS total
        FROM work_orders
        GROUP BY COALESCE(status, 'Unknown')
    """)

    work_order_status = {
        row["label"]: row["total"]
        for row in cursor.fetchall()
    }

    # Total work orders
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM work_orders
    """)

    total_work_orders = cursor.fetchone()["total"]

    # Resolved work orders
    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM work_orders
        WHERE status = 'Resolved'
    """)

    resolved_work_orders = cursor.fetchone()["total"]

    conn.close()

    resolution_rate = (
        round(
            resolved_work_orders
            / total_work_orders * 100,
            1
        )
        if total_work_orders > 0
        else 0
    )

    return {
        "categories": categories,
        "priorities": priorities,
        "departments": departments,
        "work_order_status": work_order_status,
        "total_work_orders": total_work_orders,
        "resolved_work_orders": resolved_work_orders,
        "resolution_rate": resolution_rate
    }
