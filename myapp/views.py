from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.hashers import make_password
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.utils.cache import add_never_cache_headers
from django.views.decorators.csrf import csrf_protect
from django.urls import reverse
from django.db.models import Sum, Q, Avg
from django.template.loader import get_template
from django.http import Http404, HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from datetime import datetime, timedelta, time
from django.db.models import Case, When, Value, CharField
from django.db.models.functions import Concat
from django.utils import timezone
from django.db.models import Sum
from django.db.models.functions import TruncMonth, TruncQuarter
from django.db.models import Count  
from .models import User, Budget, Proposal, Project, BudgetTransaction, Task
import datetime
from django.core.exceptions import ValidationError
from django.core.files.storage import FileSystemStorage
import csv
from collections import defaultdict
from django.views.decorators.http import require_POST
from django.http import JsonResponse
import json
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
from django.utils.dateparse import parse_date
from django.contrib.auth import update_session_auth_hash
from decimal import Decimal
import math
from geopy.geocoders import Nominatim # type: ignore

#Remove cache
def add_no_cache_headers(response):
    add_never_cache_headers(response)
    return response



# Login
@csrf_protect
def index_view(request):
    if request.method == "POST":
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        # Authenticate the user using the email as the username
        user = authenticate(request, username=email, password=password)

        if user is not None:
            login(request, user)
            print(f"Authenticated user: {user.email}, Role: {user.role}")  # Debug print

            # Redirect based on user role
            if user.role == 'admin':
                return redirect('administrator_dashboard_url')
            else:
                messages.error(request, 'Role not recognized.')  # In case role is unexpected
                return redirect('index_url')  # Redirect to login in case of unrecognized role
        else:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'index.html', {'messages': messages.get_messages(request)})  # Pass messages to template

    return render(request, 'index.html')



# Logout
def logout_view(request):
    logout(request)
    response = redirect('index_url') 
    return response



# Haversine formula
def haversine_distance(lat1, lon1, lat2, lon2):
    R = 6371  # Earth radius in km
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c





# Administrator
@login_required
def administrator_dashboard_view(request):
    tasks_qs = Task.objects.select_related('project', 'assigned_to').all()

    tasks = []
    for t in tasks_qs:
        # Handle project title safely
        project_title = getattr(t.project, 'project_title', None) or str(t.project)

        # Handle assigned_to safely (using full_name)
        assigned_to_name = ""
        if t.assigned_to:
            assigned_to_name = (
                t.assigned_to.full_name()
                if hasattr(t.assigned_to, 'full_name')
                else str(t.assigned_to)
            )

        tasks.append({
            'id': t.id,
            'title': t.title or '',
            'description': t.description or '',
            'project_title': project_title,
            'assigned_to': assigned_to_name,
            'status': t.status or '',
            'due_date': t.due_date.isoformat() if t.due_date else '',
            'latitude': float(t.latitude) if t.latitude is not None else None,
            'longitude': float(t.longitude) if t.longitude is not None else None,
        })

    context = {
        'tasks_json': json.dumps(tasks),
    }
    return render(request, 'administrator/dashboard.html', context)

# ----------------------------
# Administrator User Management Views
# ----------------------------


def administrator_users_view(request):
    users = User.objects.all().order_by('-date_joined')
    return render(request, 'administrator/users.html', {'users': users})

def administrator_users_add_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name')
        middle_name = request.POST.get('middle_name')
        last_name = request.POST.get('last_name')
        suffix = request.POST.get('suffix')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        contact_number = request.POST.get('contact_number')
        address = request.POST.get('address')
        sex = request.POST.get('sex')
        civil_status = request.POST.get('civil_status')
        role = request.POST.get('role')
        profile_picture = request.FILES.get('profile_picture')

        # ✅ Validate passwords
        if password != confirm_password:
            messages.error(request, "Passwords do not match!")
            return redirect('administrator_users_url')

        # ✅ Check for duplicates
        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists!")
            return redirect('administrator_users_url')
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists!")
            return redirect('administrator_users_url')

        # ✅ Create user
        user = User.objects.create(
            username=username,
            email=email,
            first_name=first_name,
            middle_name=middle_name,
            last_name=last_name,
            suffix=suffix,
            contact_number=contact_number,
            address=address,
            sex=sex,
            civil_status=civil_status,
            role=role,
            profile_picture=profile_picture,
            password=make_password(password),
        )

        messages.success(request, f"User '{user.username}' added successfully!")
        return redirect('administrator_users_url')

    return redirect('administrator_users_url')

def administrator_users_update_view(request, user_id):
    user = get_object_or_404(User, id=user_id)

    if request.method == 'POST':
        username = request.POST.get('username')
        first_name = request.POST.get('first_name')
        middle_name = request.POST.get('middle_name')
        last_name = request.POST.get('last_name')
        suffix = request.POST.get('suffix')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        contact_number = request.POST.get('contact_number')
        address = request.POST.get('address')
        sex = request.POST.get('sex')
        civil_status = request.POST.get('civil_status')
        role = request.POST.get('role')
        profile_picture = request.FILES.get('profile_picture')

        # ✅ Duplicate check (excluding self)
        if User.objects.filter(email=email).exclude(id=user.id).exists():
            messages.error(request, "Email already exists!")
            return redirect('administrator_users_url')

        # ✅ Update fields
        user.username = username
        user.first_name = first_name
        user.middle_name = middle_name
        user.last_name = last_name
        user.suffix = suffix
        user.email = email
        user.contact_number = contact_number
        user.address = address
        user.sex = sex
        user.civil_status = civil_status
        user.role = role

        # ✅ Update profile picture only if uploaded
        if profile_picture:
            user.profile_picture = profile_picture

        # ✅ Password update
        if password:
            if password != confirm_password:
                messages.error(request, "Passwords do not match!")
                return redirect('administrator_users_url')
            user.password = make_password(password)

        user.save()
        messages.success(request, f"User '{user.username}' updated successfully!")
        return redirect('administrator_users_url')

    return redirect('administrator_users_url')



# --------------------------
# Administrator: Budget List
# --------------------------
def administrator_budgets_view(request):
    budgets = Budget.objects.all().order_by('-date_created')
    return render(request, 'administrator/budgets.html', {'budgets': budgets})

# --------------------------
# Administrator: Add Budget
# --------------------------
def administrator_budgets_add_view(request):
    if request.method == 'POST':
        fiscal_year = request.POST.get('fiscal_year')
        fund_source = request.POST.get('fund_source')
        total_amount = request.POST.get('total_amount') or '0.00'
        remaining_amount = request.POST.get('remaining_amount') or total_amount
        budget_document = request.FILES.get('budget_document')
        try:
            budget = Budget.objects.create(
                fiscal_year=fiscal_year,
                fund_source=fund_source,
                total_amount=Decimal(total_amount),
                remaining_amount=Decimal(remaining_amount),
                budget_document=budget_document,
                created_by=request.user
            )
            messages.success(request, 'Budget added successfully.')
        except ValidationError as e:
            messages.error(request, f"Error: {e}")
        return redirect('administrator_budgets_url')

# --------------------------
# Administrator: Edit Budget
# --------------------------
def administrator_budgets_update_view(request, budget_id):
    budget = get_object_or_404(Budget, id=budget_id)
    if request.method == 'POST':
        fiscal_year = request.POST.get('fiscal_year')
        fund_source = request.POST.get('fund_source')
        total_amount = request.POST.get('total_amount') or '0.00'
        remaining_amount = request.POST.get('remaining_amount') or total_amount
        budget_document = request.FILES.get('budget_document')
        try:
            budget.fiscal_year = fiscal_year
            budget.fund_source = fund_source
            budget.total_amount = Decimal(total_amount)
            budget.remaining_amount = Decimal(remaining_amount)
            if budget_document:
                budget.budget_document = budget_document
            budget.full_clean()
            budget.save()
            messages.success(request, 'Budget updated successfully.')
        except ValidationError as e:
            messages.error(request, f"Error: {e}")
        return redirect('administrator_budgets_url')



# -------------------------
# List Proposals
# -------------------------
def administrator_proposals_view(request):
    proposals = Proposal.objects.select_related('submitted_by', 'budget').all()
    budgets = Budget.objects.filter(status='active')
    context = {
        'proposals': proposals,
        'budgets': budgets,
    }
    return render(request, 'administrator/proposals.html', context)

# -------------------------
# Add Proposal
# -------------------------
def administrator_proposals_add_view(request):
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        proposed_amount = request.POST.get('proposed_amount') or 0
        budget_id = request.POST.get('budget')
        document = request.FILES.get('document')

        budget = Budget.objects.get(pk=budget_id) if budget_id else None

        proposal = Proposal(
            title=title,
            description=description,
            submitted_by=request.user,
            proposed_amount=Decimal(proposed_amount),
            budget=budget,
            document=document
        )

        try:
            proposal.full_clean()
            proposal.save()
            messages.success(request, 'Proposal added successfully.')
        except ValidationError as e:
            messages.error(request, e)
        
    return redirect('administrator_proposals_url')


# -------------------------
# Update Proposal
# -------------------------
def administrator_proposals_update_view(request, pk):
    proposal = get_object_or_404(Proposal, pk=pk)
    if request.method == 'POST':
        proposal.title = request.POST.get('title')
        proposal.description = request.POST.get('description')
        proposal.proposed_amount = Decimal(request.POST.get('proposed_amount') or 0)
        approved_amount = request.POST.get('approved_amount')
        proposal.approved_amount = Decimal(approved_amount) if approved_amount else None
        budget_id = request.POST.get('budget')
        proposal.budget = Budget.objects.get(pk=budget_id) if budget_id else None
        proposal.status = request.POST.get('status')
        document = request.FILES.get('document')
        if document:
            proposal.document = document

        try:
            proposal.full_clean()
            proposal.save()
            messages.success(request, 'Proposal updated successfully.')
        except ValidationError as e:
            messages.error(request, e)

    return redirect('administrator_proposals_url')





# ---------------------------
# Project List / Dashboard
# ---------------------------
def administrator_projects_view(request):
    projects = Project.objects.select_related('proposal', 'budget', 'project_leader').all()
    budgets = Budget.objects.filter(status='active')
    proposals = Proposal.objects.filter(status='approved')
    context = {
        'projects': projects,
        'budgets': budgets,
        'proposals': proposals,
    }
    return render(request, 'administrator/projects.html', context)

# ---------------------------
# Add Project
# ---------------------------
def administrator_projects_add_view(request):
    if request.method == 'POST':
        project_title = request.POST.get('project_title')
        project_description = request.POST.get('project_description')
        approved_budget = request.POST.get('approved_budget') or Decimal('0.00')
        budget_id = request.POST.get('budget')
        project_leader_id = request.POST.get('project_leader')
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        proposal_id = request.POST.get('proposal')
        supporting_documents = request.FILES.get('supporting_documents')

        budget = Budget.objects.get(id=budget_id) if budget_id else None
        proposal = Proposal.objects.get(id=proposal_id) if proposal_id else None
        project_leader = request.user if not project_leader_id else None  # Modify if leader selection implemented

        Project.objects.create(
            project_title=project_title,
            project_description=project_description,
            approved_budget=approved_budget,
            budget=budget,
            proposal=proposal,
            project_leader=project_leader,
            start_date=start_date or None,
            end_date=end_date or None,
            supporting_documents=supporting_documents
        )
        messages.success(request, 'Project added successfully.')
        return redirect('administrator_projects_url')

# ---------------------------
# Edit Project
# ---------------------------
def administrator_projects_update_view(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        project.project_title = request.POST.get('project_title')
        project.project_description = request.POST.get('project_description')
        project.approved_budget = request.POST.get('approved_budget') or Decimal('0.00')

        budget_id = request.POST.get('budget')
        project.budget = Budget.objects.get(id=budget_id) if budget_id else None

        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        project.start_date = start_date or None
        project.end_date = end_date or None

        project.status = request.POST.get('status')
        project.save()
        messages.success(request, 'Project updated successfully.')
        return redirect('administrator_projects_url')


# -------------------------
# ADMINISTRATOR: Task Views
# -------------------------

def administrator_task_list_view(request):
    tasks = Task.objects.select_related('project', 'assigned_to').all()
    projects = Project.objects.all()
    users = User.objects.all()

    context = {
        'tasks': tasks,
        'projects': projects,
        'users': users,
        'status_choices': Task.STATUS_CHOICES,
    }
    return render(request, 'administrator/tasks.html', context)


def administrator_task_create_view(request):
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        project_id = request.POST.get('project')
        assigned_to_id = request.POST.get('assigned_to')
        due_date = request.POST.get('due_date')
        latitude = request.POST.get('latitude')
        longitude = request.POST.get('longitude')

        project = Project.objects.get(id=project_id)
        assigned_to = User.objects.get(id=assigned_to_id) if assigned_to_id else None

        Task.objects.create(
            title=title,
            description=description,
            project=project,
            assigned_to=assigned_to,
            due_date=due_date,
            latitude=latitude,
            longitude=longitude,
        )
        messages.success(request, "Task created successfully!")
        return redirect('administrator_task_list_url')


def administrator_task_edit_view(request):
    if request.method == 'POST':
        task_id = request.POST.get('id')
        task = get_object_or_404(Task, id=task_id)

        task.title = request.POST.get('title')
        task.description = request.POST.get('description')
        task.project_id = request.POST.get('project')
        task.assigned_to_id = request.POST.get('assigned_to') or None
        task.due_date = request.POST.get('due_date')
        task.status = request.POST.get('status')
        task.latitude = request.POST.get('latitude')
        task.longitude = request.POST.get('longitude')
        task.save()

        messages.success(request, "Task updated successfully!")
        return redirect('administrator_task_list_url')



# Administrator Reports
@login_required
def administrator_reports_view(request):
    # Initialize geocoder
    geolocator = Nominatim(user_agent="admin_reports")

    # Fetch all budgets ordered by fiscal year
    budgets = Budget.objects.all().order_by('fiscal_year')

    report_data = []
    fiscal_years = []
    total_amounts = []
    remaining_amounts = []
    spent_amounts = []
    project_task_grouped = []

    for budget in budgets:
        projects = budget.projects.all()
        total_projects = projects.count()
        tasks_count = Task.objects.filter(project__in=projects).count()

        # Count projects by status
        status_counts = {
            'proposal': projects.filter(status='proposal').count(),
            'ongoing': projects.filter(status='ongoing').count(),
            'completed': projects.filter(status='completed').count(),
            'terminated': projects.filter(status='terminated').count(),
        }

        # Prepare report row
        report_data.append({
            'fiscal_year': budget.fiscal_year,
            'total_budget': float(budget.total_amount),
            'spent_budget': float(budget.total_amount - budget.remaining_amount),
            'remaining_budget': float(budget.remaining_amount),
            'total_projects': total_projects,
            **status_counts,
            'total_tasks': tasks_count,
        })

        # For Chart.js
        fiscal_years.append(budget.fiscal_year)
        total_amounts.append(float(budget.total_amount))
        remaining_amounts.append(float(budget.remaining_amount))
        spent_amounts.append(float(budget.total_amount - budget.remaining_amount))

        # Grouped Project-Task data
        for project in projects:
            task_list = []
            for task in project.tasks.all():
                location_name = "N/A"
                if task.latitude and task.longitude:
                    try:
                        location = geolocator.reverse((task.latitude, task.longitude), exactly_one=True)
                        if location:
                            location_name = location.address
                    except Exception as e:
                        location_name = "N/A"

                task_list.append({
                    'task_title': task.title,
                    'location_name': location_name,
                    'task_status': task.status,
                    'assigned_to': task.assigned_to.get_full_name() if task.assigned_to else 'Unassigned',
                })

            project_task_grouped.append({
                'project_title': project.project_title,
                'approved_budget': float(project.approved_budget),
                'tasks': task_list
            })

    context = {
        'report_data': report_data,
        'fiscal_years': fiscal_years,
        'total_amounts': total_amounts,
        'remaining_amounts': remaining_amounts,
        'spent_amounts': spent_amounts,
        'project_task_grouped': project_task_grouped,
    }

    return render(request, 'administrator/reports.html', context)


@login_required
def administrator_settings_view(request):
    user = request.user  # currently logged-in user

    if request.method == "POST":
        user.first_name = request.POST.get('first_name')
        user.middle_name = request.POST.get('middle_name')
        user.last_name = request.POST.get('last_name')
        user.suffix = request.POST.get('suffix')
        user.sex = request.POST.get('sex')
        user.civil_status = request.POST.get('civil_status')
        user.contact_number = request.POST.get('contact_number')
        user.email = request.POST.get('email')
        user.address = request.POST.get('address')

        if 'profile_picture' in request.FILES:
            user.profile_picture = request.FILES['profile_picture']

        user.save()
        messages.success(request, "Your profile has been updated successfully!")
        return redirect('administrator_settings_url')

    return render(request, 'administrator/settings.html', {'user': user})


@login_required
def administrator_change_password_view(request):
    if request.method == "POST":
        old_password = request.POST.get('old_password')
        new_password1 = request.POST.get('new_password1')
        new_password2 = request.POST.get('new_password2')

        user = request.user

        # Check if old password matches
        if not user.check_password(old_password):
            messages.error(request, "Your old password is incorrect.")
            return redirect('administrator_settings_url')

        # Validate new passwords
        if new_password1 != new_password2:
            messages.error(request, "New passwords do not match.")
            return redirect('administrator_settings_url')

        # Set and save new password
        user.set_password(new_password1)
        user.save()

        # Log the user out after successful password change
        logout(request)
        messages.success(request, "Your password has been changed. Please log in again.")
        return redirect('logout_url')  # Change this to your login URL name

    return redirect('administrator_settings_url')










































































