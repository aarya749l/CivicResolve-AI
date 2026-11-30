import streamlit as st
import uuid
import json
from agents.workflow import run_multi_agent_workflow
from pathlib import Path
from datetime import datetime


from database import (
    init_db,
    add_complaint,
    get_complaint,
    get_recent_complaints,
    get_complaint_count,
    update_analysis,
    admin_decide_complaint,
    get_all_work_orders,
    update_work_order_status,
    get_admin_analytics
)

# Initialize application
init_db()

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

st.set_page_config(
    page_title="CivicResolve AI",
    page_icon="🏙️",
    layout="wide"
)


# Sidebar
st.sidebar.title("🏙️ CivicResolve AI")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "Submit Complaint",
        "Track Complaint",
        "Admin Panel"
    ]
)


# ------------------------------------------------
# DASHBOARD
# ------------------------------------------------

if page == "Dashboard":

    st.title("🏙️ CivicResolve AI")

    st.subheader(
        "Autonomous Civic Issue Resolution System"
    )

    st.write(
        "AI-powered multi-agent platform for intelligent "
        "civic complaint processing and management."
    )

    total = get_complaint_count()

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Complaints", total)
    col2.metric("AI Agents", "5")
    col3.metric("System Status", "Online")

    st.divider()

    st.subheader("Recent Complaints")

    complaints = get_recent_complaints()

    if complaints:

        st.dataframe(
            complaints,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No complaints submitted yet.")

    st.divider()

    st.success(
        "Welcome! Submit a civic complaint to start "
        "the complaint processing workflow."
    )


# ------------------------------------------------
# SUBMIT COMPLAINT
# ------------------------------------------------

elif page == "Submit Complaint":

    st.title("📝 Submit a Civic Complaint")

    st.write(
        "Report a problem in your locality. "
        "Our AI system will process your complaint."
    )

    with st.form("complaint_form"):

        description = st.text_area(
            "Complaint Description",
            placeholder=(
                "Example: There is a large pothole "
                "near the main road..."
            ),
            max_chars=1000
        )

        location = st.text_input(
            "Location",
            placeholder="Enter area, road or landmark"
        )

        category = st.selectbox(
            "Issue Category (optional)",
            [
                "Not sure",
                "Road Damage / Pothole",
                "Garbage / Waste",
                "Water Leakage",
                "Streetlight Problem",
                "Drainage / Sanitation",
                "Other"
            ]
        )

        uploaded_image = st.file_uploader(
            "Upload a photograph (optional)",
            type=["jpg", "jpeg", "png", "webp"]
        )

        st.caption(
            "Maximum image size: 5 MB. "
            "Do not upload photographs containing "
            "sensitive personal information."
        )

        submitted = st.form_submit_button(
            "🚀 Submit Complaint",
            use_container_width=True
        )

        if submitted:

            # Validate description
            if not description.strip():
                st.error("Please enter a complaint description.")

            elif not location.strip():
                st.error("Please enter the complaint location.")

            elif len(description.strip()) < 10:
                st.error(
                    "Please provide a more detailed description."
                )

            elif (
                uploaded_image is not None
                and len(uploaded_image.getvalue()) > 5 * 1024 * 1024
            ):
                st.error("Image must be smaller than 5 MB.")

            else:

                # Generate unique complaint ID
                complaint_id = (
                    "CR-"
                    + datetime.now().strftime("%Y%m%d")
                    + "-"
                    + uuid.uuid4().hex[:6].upper()
                )

                # Save uploaded image
                image_path = None

                if uploaded_image is not None:

                    extension = Path(
                        uploaded_image.name
                    ).suffix.lower()

                    image_name = (
                        complaint_id + extension
                    )

                    image_path = str(
                        UPLOAD_DIR / image_name
                    )

                    with open(image_path, "wb") as file:
                        file.write(
                            uploaded_image.getvalue()
                        )

                # Save complaint to database
                try:

                    add_complaint(
                        complaint_id=complaint_id,
                        description=description.strip(),
                        location=location.strip(),
                        category=category,
                        image_path=image_path
                    )

                    st.session_state["last_complaint_id"] = (
                        complaint_id
                    )

                    st.success(
                        "Your complaint has been submitted successfully!"
                    )

                    st.subheader("Complaint Details")

                    st.code(complaint_id)

                    st.info(
                        "Save this complaint ID to track "
                        "your complaint later."
                    )

                except Exception as error:

                    # Clean up image if database insert fails
                    if image_path and Path(image_path).exists():
                        Path(image_path).unlink()

                    st.error(
                        f"Could not save complaint: {error}"
                    )



# ------------------------------------------------
# TRACK COMPLAINT
# ------------------------------------------------

elif page == "Track Complaint":

    st.title("🔍 Track Your Complaint")

    complaint_id = st.text_input(
        "Enter your Complaint ID",
        placeholder="Example: CR-20261128-ABC123"
    )

    if st.button("Track Complaint"):

        if not complaint_id.strip():

            st.warning("Please enter a complaint ID.")

        else:

            complaint = get_complaint(
                complaint_id.strip().upper()
            )

            if complaint:

                st.session_state["tracked_complaint"] = (
                    complaint["complaint_id"]
                )

            else:

                st.session_state["tracked_complaint"] = None
                st.error("Complaint ID not found.")

    tracked_id = st.session_state.get(
        "tracked_complaint"
    )

    if tracked_id:

        complaint = get_complaint(tracked_id)

        if complaint:

            st.success("Complaint found!")

            st.write(
                "**Complaint ID:**",
                complaint["complaint_id"]
            )

            st.write(
                "**Description:**",
                complaint["description"]
            )

            st.write(
                "**Location:**",
                complaint["location"]
            )

            st.write(
                "**Status:**",
                complaint["status"]
            )

            # Show uploaded photograph
            if complaint.get("image_path"):

                if Path(complaint["image_path"]).exists():

                    st.image(
                        complaint["image_path"],
                        caption="Submitted Photograph",
                        width=400
                    )

            st.divider()

            st.subheader("🤖 AI Complaint Analysis")

            if complaint["ai_summary"]:

                st.success("AI analysis available.")

                col1, col2 = st.columns(2)

                col1.metric(
                    "Priority Score",
                    f"{complaint['priority_score']}/100"
                )

                col2.metric(
                    "Priority Level",
                    complaint["priority_level"]
                )

                st.write(
                    "**AI Summary:**",
                    complaint["ai_summary"]
                )

                st.write(
                    "**Category:**",
                    complaint["category"]
                )

                st.write(
                    "**Department:**",
                    complaint["department"]
                )

                st.write(
                    "**Reason:**",
                    complaint["ai_reasoning"]
                )

                st.write(
                    "**Image Observation:**",
                    complaint["image_observation"]
                )

                st.write(
                    "**Action Plan:**",
                    complaint["action_plan"]
                )

                st.write(
                    "**AI Confidence:**",
                    f"{complaint['ai_confidence']:.0%}"
                )

                st.divider()

                st.subheader("🧩 Agent Execution Log")

                agent_logs = complaint.get("agent_logs")

                if agent_logs:

                    try:

                        logs = json.loads(agent_logs)

                        for log in logs:

                            with st.expander(
                                log.get("agent", "AI Agent")
                            ):

                                st.write(
                                    "**Status:**",
                                    log.get("status", "Unknown")
                                )

                                st.write(
                                    "**Output:**",
                                    log.get("output", "")
                                )

                    except Exception:

                        st.info("Agent logs could not be displayed.")

                else:

                    st.info("No agent execution logs available yet.")

                st.caption(
                    "AI-generated recommendations require "
                    "human verification."
                )

            else:

                st.info(
                    "This complaint has not been analyzed by AI yet."
                )

                if st.button(
                    "🧠 Analyze Complaint with Gemini AI",
                    use_container_width=True
                ):

                    try:

                        with st.spinner(
                            "🤖 Multi-agent system is processing "
                            "your complaint..."
                        ):

                            result = run_multi_agent_workflow(
                                complaint_id=tracked_id,
                                description=complaint["description"],
                                location=complaint["location"],
                                image_path=complaint.get("image_path")
                            )

                            # Convert workflow state into database format
                            analysis = {
                                "is_valid": result.get("is_valid", False),
                                "category": result.get(
                                    "category",
                                    "Unclassified"
                                ),
                                "ai_summary": result.get(
                                    "ai_summary",
                                    "No summary generated"
                                ),
                                "priority_score": result.get(
                                    "priority_score",
                                    0
                                ),
                                "priority_level": result.get(
                                    "priority_level",
                                    "Low"
                                ),
                                "department": result.get(
                                    "department",
                                    "General Civic Administration"
                                ),
                                "reason": result.get(
                                    "priority_reason",
                                    result.get("verification_reason", "")
                                ),
                                "image_observation": result.get(
                                    "image_observation",
                                    "No image observation"
                                ),
                                "action_plan": result.get(
                                    "action_plan",
                                    "No action plan generated"
                                ),
                                "confidence": result.get(
                                    "confidence",
                                    0.0
                                ),
                                "agent_logs": result.get("agent_logs", [])
                            }

                            update_analysis(
                                tracked_id,
                                analysis
                            )

                        st.success(
                            "Multi-agent workflow completed!"
                        )
                        st.rerun()

                    except Exception as error:

                        st.error(
                            f"Multi-agent processing failed: {error}"
                        )

# ------------------------------------------------
# ADMIN PANEL
# ------------------------------------------------

elif page == "Admin Panel":

    st.title("🏛️ CivicResolve AI - Admin Dashboard")

    complaints = get_recent_complaints(limit=100)
    work_orders = get_all_work_orders()

    total_complaints = get_complaint_count()

    pending_review = 0

    for item in complaints:

        full_record = get_complaint(
            item["complaint_id"]
        )

        if full_record:

            if (
                full_record.get("approval_status")
                == "Pending Human Review"
            ):
                pending_review += 1

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Registered Complaints",
        total_complaints
    )

    col2.metric(
        "Pending Review",
        pending_review
    )

    col3.metric(
        "Work Orders",
        len(work_orders)
    )

    st.divider()

    tab1, tab2, tab3, tab4 = st.tabs([
    "📋 Complaint Records",
    "🧑‍⚖️ AI Review & Approval",
    "🛠️ Department Work Orders",
    "📊 Analytics"
])

    # --------------------------------------------
    # TAB 1: COMPLAINT RECORDS
    # --------------------------------------------

    with tab1:

        st.subheader("Complaint Records")

        if complaints:

            for item in complaints:

                category = (
                    item.get("category")
                    or "Unclassified"
                )

                with st.expander(
                    f"{item['complaint_id']} - {category}"
                ):

                    st.write(
                        "**Description:**",
                        item["description"]
                    )

                    st.write(
                        "**Location:**",
                        item["location"]
                    )

                    st.write(
                        "**Status:**",
                        item["status"]
                    )

        else:

            st.info("No complaints available.")

    # --------------------------------------------
    # TAB 2: HUMAN REVIEW
    # --------------------------------------------

    with tab2:

        st.subheader("AI Complaint Review")

        review_items = []

        for item in complaints:

            full_record = get_complaint(
                item["complaint_id"]
            )

            if full_record:

                if (
                    full_record.get("approval_status")
                    == "Pending Human Review"
                ):

                    review_items.append(full_record)

        if review_items:

            complaint_ids = [
                item["complaint_id"]
                for item in review_items
            ]

            selected_id = st.selectbox(
                "Select complaint for review",
                complaint_ids
            )

            selected = get_complaint(selected_id)

            if selected:

                st.markdown("### Complaint Details")

                st.write(
                    "**Description:**",
                    selected["description"]
                )

                st.write(
                    "**Location:**",
                    selected["location"]
                )

                st.write(
                    "**AI Summary:**",
                    selected.get("ai_summary")
                    or "Not available"
                )

                st.write(
                    "**Priority:**",
                    selected.get("priority_level")
                    or "Not available"
                )

                st.write(
                    "**Priority Score:**",
                    selected.get("priority_score")
                    or 0
                )

                st.write(
                    "**Department:**",
                    selected.get("department")
                    or "Not assigned"
                )

                st.write(
                    "**Proposed Action Plan:**",
                    selected.get("action_plan")
                    or "Not available"
                )

                st.divider()

                with st.form("admin_decision_form"):

                    decision = st.selectbox(
                        "Administrative decision",
                        [
                            "APPROVE",
                            "REJECT",
                            "CLARIFICATION"
                        ]
                    )

                    remarks = st.text_area(
                        "Admin remarks",
                        placeholder=(
                            "Enter reason or instructions..."
                        )
                    )

                    submitted = st.form_submit_button(
                        "Submit Decision",
                        use_container_width=True
                    )

                    if submitted:

                        try:

                            work_order_id = (
                                admin_decide_complaint(
                                    selected_id,
                                    decision,
                                    remarks
                                )
                            )

                            if decision == "APPROVE":

                                st.success(
                                    "Complaint approved. "
                                    "Work order created: "
                                    f"{work_order_id}"
                                )

                            elif decision == "REJECT":

                                st.warning(
                                    "Complaint rejected."
                                )

                            else:

                                st.info(
                                    "Clarification requested."
                                )

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Decision failed: {error}"
                            )

        else:

            st.info(
                "No complaints are currently "
                "awaiting human review."
            )

    # --------------------------------------------
    # TAB 3: WORK ORDERS
    # --------------------------------------------

    with tab3:

        st.subheader("Department Work Orders")

        work_orders = get_all_work_orders()

        if work_orders:

            for order in work_orders:

                with st.expander(
                    f"{order['work_order_id']} - "
                    f"{order['department']}"
                ):

                    st.write(
                        "**Complaint ID:**",
                        order["complaint_id"]
                    )

                    st.write(
                        "**Location:**",
                        order["location"]
                    )

                    st.write(
                        "**Priority:**",
                        order["priority_level"]
                    )

                    st.write(
                        "**Action Plan:**",
                        order["action_plan"]
                    )

                    st.write(
                        "**Current Status:**",
                        order["status"]
                    )

                    new_status = st.selectbox(
                        "Update work order status",
                        [
                            "Assigned",
                            "In Progress",
                            "Resolved"
                        ],
                        index=[
                            "Assigned",
                            "In Progress",
                            "Resolved"
                        ].index(order["status"]),
                        key=order["work_order_id"]
                    )

                    if st.button(
                        "Update Status",
                        key=(
                            "update_"
                            + order["work_order_id"]
                        )
                    ):

                        try:

                            update_work_order_status(
                                order["work_order_id"],
                                new_status
                            )

                            st.success(
                                "Work order status updated."
                            )

                            st.rerun()

                        except Exception as error:

                            st.error(
                                f"Update failed: {error}"
                            )

        else:

            st.info(
                "No work orders have been created yet."
            )
    
    # --------------------------------------------
    # TAB 4: DEPARTMENT ANALYTICS
    # --------------------------------------------

    with tab4:

        st.subheader("📊 CivicResolve AI Analytics")

        analytics = get_admin_analytics()

        categories = analytics["categories"]
        priorities = analytics["priorities"]
        departments = analytics["departments"]
        statuses = analytics["work_order_status"]

        total_work_orders = analytics[
            "total_work_orders"
        ]

        resolved_work_orders = analytics[
            "resolved_work_orders"
        ]

        resolution_rate = analytics[
            "resolution_rate"
        ]

        # KPI metrics
        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Total Complaints",
            get_complaint_count()
        )

        col2.metric(
            "Total Work Orders",
            total_work_orders
        )

        col3.metric(
            "Resolved Work Orders",
            resolved_work_orders
        )

        col4.metric(
            "Resolution Rate",
            f"{resolution_rate}%"
        )

        st.divider()

        # Complaint categories
        st.markdown("### Complaints by Category")

        if categories:

            category_data = {
                "Category": list(categories.keys()),
                "Count": list(categories.values())
            }

            st.bar_chart(
    category_data,
    x="Category",
    y="Count",
    horizontal=True,
    height=300
)

        else:

            st.info("No category data available.")

        st.divider()

        # Priority distribution
        st.markdown("### Complaint Priority Distribution")

        if priorities:

            priority_data = {
                "Priority": list(priorities.keys()),
                "Count": list(priorities.values())
            }

            st.bar_chart(
                priority_data,
                x="Priority",
                y="Count",
    horizontal=True,
    height=300
            )

        else:

            st.info("No priority data available.")

        st.divider()

        # Department workload
        st.markdown("### Department Workload")

        if departments:

            department_data = {
                "Department": list(departments.keys()),
                "Work Orders": list(
                    departments.values()
                )
            }

            st.bar_chart(
                department_data,
                x="Department",
                y="Work Orders",
    horizontal=True,
    height=300
            )

        else:

            st.info("No department work orders available.")

        st.divider()

        # Work order status
        st.markdown("### Work Order Status")

        if statuses:

            status_data = {
                "Status": list(statuses.keys()),
                "Count": list(statuses.values())
            }

            st.bar_chart(
                status_data,
                x="Status",
                y="Count",
    horizontal=True,
    height=300
            )

        else:

            st.info("No work order status data available.")

        st.caption(
            "Analytics are calculated from the CivicResolve "
            "AI SQLite database. No additional AI API "
            "calls are used."
        )
