from django.contrib import admin
from .models import (
    User, Budget, Proposal, Project,
    ProjectExpense, BudgetTransaction, ApprovalLog, Task
)

# ------------------------
# Custom User Admin
# ------------------------
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'full_name', 'email', 'role', 'status', 'date_created')
    list_filter = ('role', 'status', 'sex', 'civil_status')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    readonly_fields = ('date_created', 'date_updated')
    fieldsets = (
        ('Account Info', {
            'fields': ('username', 'password', 'email', 'role', 'status')
        }),
        ('Personal Details', {
            'fields': (
                'first_name', 'middle_name', 'last_name', 'suffix',
                'sex', 'civil_status', 'contact_number', 'address',
                'profile_picture'
            )
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')
        }),
        ('Timestamps', {
            'fields': ('last_login', 'date_joined', 'date_created', 'date_updated')
        }),
    )


# ------------------------
# Budget Admin
# ------------------------
@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ('fund_source', 'fiscal_year', 'total_amount', 'remaining_amount', 'status', 'date_allocated')
    search_fields = ('fund_source',)
    list_filter = ('status', 'fiscal_year')
    readonly_fields = ('date_created', 'date_updated')
    fieldsets = (
        ('Budget Information', {
            'fields': ('fund_source', 'fiscal_year', 'total_amount', 'remaining_amount', 'status', 'budget_document')
        }),
        ('Audit Trail', {
            'fields': ('created_by', 'date_allocated', 'date_created', 'date_updated')
        }),
    )


# ------------------------
# Proposal Admin
# ------------------------
@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ('title', 'submitted_by', 'proposed_amount', 'approved_amount', 'status', 'submission_date')
    list_filter = ('status', 'submission_date')
    search_fields = ('title', 'submitted_by__username', 'budget__fund_source')
    readonly_fields = ('submission_date', 'date_updated')
    fieldsets = (
        ('Proposal Details', {
            'fields': ('title', 'description', 'submitted_by', 'document')
        }),
        ('Budget & Funding', {
            'fields': ('proposed_amount', 'approved_amount', 'budget')
        }),
        ('Review & Status', {
            'fields': ('status', 'review_remarks')
        }),
        ('Timestamps', {
            'fields': ('submission_date', 'date_updated')
        }),
    )


# ------------------------
# Project Admin
# ------------------------
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('project_title', 'project_leader', 'approved_budget', 'status', 'start_date', 'end_date')
    list_filter = ('status',)
    search_fields = ('project_title', 'project_leader__username', 'budget__fund_source')
    readonly_fields = ('date_created', 'date_updated', 'approval_date', 'completion_date', 'total_expenses', 'remaining_project_amount')
    fieldsets = (
        ('Project Information', {
            'fields': ('proposal', 'project_title', 'project_description', 'project_leader')
        }),
        ('Budget & Status', {
            'fields': ('budget', 'approved_budget', 'status', 'supporting_documents')
        }),
        ('Timeline', {
            'fields': ('start_date', 'end_date', 'approval_date', 'completion_date')
        }),
        ('Computed Fields', {
            'fields': ('total_expenses', 'remaining_project_amount')
        }),
        ('Audit Trail', {
            'fields': ('date_created', 'date_updated')
        }),
    )


# ------------------------
# Project Expense Admin
# ------------------------
@admin.register(ProjectExpense)
class ProjectExpenseAdmin(admin.ModelAdmin):
    list_display = ('expense_title', 'project', 'expense_amount', 'expense_date', 'uploaded_by')
    search_fields = ('expense_title', 'project__project_title')
    list_filter = ('expense_date',)
    readonly_fields = ('date_created',)
    fieldsets = (
        ('Expense Details', {
            'fields': ('project', 'expense_title', 'expense_amount', 'expense_date', 'receipt_document', 'remarks')
        }),
        ('Uploader Information', {
            'fields': ('uploaded_by', 'date_created')
        }),
    )


# ------------------------
# Budget Transaction Admin
# ------------------------
@admin.register(BudgetTransaction)
class BudgetTransactionAdmin(admin.ModelAdmin):
    list_display = ('budget', 'transaction_type', 'amount', 'project', 'processed_by', 'date_transaction')
    list_filter = ('transaction_type', 'date_transaction')
    search_fields = ('budget__fund_source', 'project__project_title', 'processed_by__username')
    readonly_fields = ('date_transaction',)
    fieldsets = (
        ('Transaction Info', {
            'fields': ('budget', 'project', 'transaction_type', 'amount', 'description')
        }),
        ('Processed By', {
            'fields': ('processed_by', 'date_transaction')
        }),
    )


# ------------------------
# Approval Log Admin
# ------------------------
@admin.register(ApprovalLog)
class ApprovalLogAdmin(admin.ModelAdmin):
    list_display = ('proposal', 'action', 'reviewed_by', 'date')
    list_filter = ('action', 'date')
    search_fields = ('proposal__title', 'reviewed_by__username')
    readonly_fields = ('date',)
    fieldsets = (
        ('Approval Details', {
            'fields': ('proposal', 'reviewed_by', 'action', 'remarks')
        }),
        ('Timestamps', {
            'fields': ('date',)
        }),
    )


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'assigned_to', 'status', 'due_date', 'completion_date', 'latitude', 'longitude')
    list_filter = ('status', 'project', 'assigned_to')
    search_fields = ('title', 'description', 'project__title', 'assigned_to__username')
    ordering = ('-due_date',)
    autocomplete_fields = ['project', 'assigned_to']
    list_per_page = 20

    fieldsets = (
        ('Task Information', {
            'fields': ('project', 'title', 'description', 'assigned_to')
        }),
        ('Schedule', {
            'fields': ('due_date', 'completion_date')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Location (GIS Mapping)', {
            'fields': ('latitude', 'longitude')
        }),
    )