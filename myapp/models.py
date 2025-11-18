from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models, transaction
from django.conf import settings
from django.utils import timezone
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
import uuid
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db.models import Sum
from django.utils import timezone
from django.dispatch import receiver
from django.db.models.signals import post_save, pre_save
from decimal import Decimal

# User Manager
class CustomUserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        if not username:
            raise ValueError('The Username field must be set')
        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        return self.create_user(username, password, **extra_fields)

# ----------------------------
# Custom User Model for DOST TMS
# ----------------------------
class User(AbstractUser):
    # Role choices based on your project users
    ROLE_CHOICES = [
        ('admin', 'Administrator'),
        ('project_manager', 'Project Manager'),
        ('dost_staff', 'DOST Staff'),
        ('partner_agency', 'Partner Agency'),
        ('researcher', 'Researcher/Innovator'),
    ]
    role = models.CharField(max_length=50, choices=ROLE_CHOICES, default='dost_staff')

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('deactivated', 'Deactivated'),
    ]
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='active')

    # Personal details
    first_name = models.CharField(max_length=50, blank=True, null=True)
    middle_name = models.CharField(max_length=50, blank=True, null=True)
    last_name = models.CharField(max_length=50, blank=True, null=True)
    suffix = models.CharField(max_length=10, blank=True, null=True)

    sex_choices = [
        ('male', 'Male'),
        ('female', 'Female'),
    ]
    sex = models.CharField(max_length=6, choices=sex_choices, blank=True, null=True)

    civil_status_choices = [
        ('single', 'Single'),
        ('married', 'Married'),
    ]
    civil_status = models.CharField(max_length=10, choices=civil_status_choices, blank=True, null=True)

    contact_number = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(unique=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profile_pictures/', blank=True, null=True)

    # Audit trail fields
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    objects = CustomUserManager()

    # Full name display
    def full_name(self):
        """Return formatted full name: First M. Last, Suffix"""
        def cap(name):
            return ' '.join(word.capitalize() for word in name.split()) if name else ''

        first = cap(self.first_name)
        middle = f"{self.middle_name[0].upper()}." if self.middle_name else ''
        last = cap(self.last_name)
        suffix = self.suffix if self.suffix else ''
        return ' '.join(filter(None, [first, middle, last, suffix]))

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"




# -------------------------
# Budget (Master fund)
# -------------------------
class Budget(models.Model):
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('exhausted', 'Exhausted'),
        ('archived', 'Archived'),
    )

    fiscal_year = models.PositiveIntegerField()
    fund_source = models.CharField(max_length=255)  # e.g., "DOST Grant (FY2025)"
    total_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    remaining_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    date_allocated = models.DateField(default=timezone.now)
    budget_document = models.FileField(upload_to='budget_documents/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name='created_budgets')
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.remaining_amount > self.total_amount:
            raise ValidationError("remaining_amount cannot exceed total_amount")

    def __str__(self):
        return f"{self.fund_source} ({self.fiscal_year}) — Remaining: {self.remaining_amount}"

    def deduct(self, amount):
        """
        Deduct amount from remaining_amount. Raises ValidationError if insufficient funds.
        """
        if amount is None:
            amount = Decimal('0.00')
        amount = Decimal(amount)
        if amount <= 0:
            raise ValidationError("Deduction amount must be positive.")
        if self.remaining_amount < amount:
            raise ValidationError("Insufficient funds in this budget.")
        self.remaining_amount = (self.remaining_amount - amount).quantize(Decimal('0.01'))
        if self.remaining_amount == Decimal('0.00'):
            self.status = 'exhausted'
        self.save(update_fields=['remaining_amount', 'status', 'date_updated'])

    def refund(self, amount):
        amount = Decimal(amount)
        if amount <= 0:
            raise ValidationError("Refund amount must be positive.")
        self.remaining_amount = (self.remaining_amount + amount).quantize(Decimal('0.01'))
        if self.remaining_amount > Decimal('0.00') and self.status == 'exhausted':
            self.status = 'active'
        self.save(update_fields=['remaining_amount', 'status', 'date_updated'])


# -------------------------
# Proposal (submitted before approval)
# -------------------------
class Proposal(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('for_review', 'For Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('needs_revision', 'Needs Revision'),
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                     related_name='submitted_proposals')
    submission_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # requested and approved amounts
    proposed_amount = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    # approved_amount can be set by approver (may be equal or lower than proposed_amount)
    approved_amount = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True)

    # The budget the proposal is intended to use (select appropriate fund)
    budget = models.ForeignKey(Budget, on_delete=models.PROTECT, related_name='proposals', null=True, blank=True)

    # upload actual proposal document (PDF etc.)
    document = models.FileField(upload_to='proposals/', blank=True, null=True)

    review_remarks = models.TextField(blank=True, null=True)
    date_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} — {self.get_status_display()}"

    def clean(self):
        # if approved_amount is set, must be non-negative and not exceed proposed_amount
        if self.approved_amount is not None:
            if self.approved_amount < 0:
                raise ValidationError("approved_amount must be >= 0")
            if self.approved_amount > self.proposed_amount:
                # allow but warn/raise - typically approved_amount <= proposed_amount
                raise ValidationError("approved_amount cannot exceed proposed_amount.")


# -------------------------
# Project (created when a proposal is approved)
# -------------------------
class Project(models.Model):
    STATUS_CHOICES = (
        ('proposal', 'Proposal'),
        ('ongoing', 'Ongoing'),
        ('completed', 'Completed'),
        ('terminated', 'Terminated'),
    )

    proposal = models.OneToOneField(Proposal, on_delete=models.SET_NULL, null=True, related_name='project')
    project_title = models.CharField(max_length=255)
    project_description = models.TextField(blank=True)
    approved_budget = models.DecimalField(max_digits=18, decimal_places=2, default=Decimal('0.00'))
    budget = models.ForeignKey(Budget, on_delete=models.PROTECT, related_name='projects', null=True, blank=True)
    project_leader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                       related_name='led_projects')
    start_date = models.DateField(blank=True, null=True)
    end_date = models.DateField(blank=True, null=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='proposal')
    approval_date = models.DateTimeField(blank=True, null=True)
    completion_date = models.DateTimeField(blank=True, null=True)

    supporting_documents = models.FileField(upload_to='project_documents/', blank=True, null=True)
    date_created = models.DateTimeField(auto_now_add=True)
    date_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.project_title} — {self.get_status_display()}"

    @property
    def total_expenses(self):
        """Total of all project expenses (sum)."""
        agg = self.expenses.aggregate(total=Sum('expense_amount'))['total']
        return agg or Decimal('0.00')

    @property
    def remaining_project_amount(self):
        """Remaining amount from approved budget after expenses."""
        return (self.approved_budget - self.total_expenses).quantize(Decimal('0.01'))


# -------------------------
# BudgetTransaction — logging allocations/deductions/refunds
# -------------------------
class BudgetTransaction(models.Model):
    TYPE_CHOICES = (
        ('allocation', 'Allocation'),   # initial load into budget
        ('deduction', 'Deduction'),     # deduction for approved project
        ('reallocation', 'Reallocation'),
        ('refund', 'Refund'),           # returned funds from project
    )

    budget = models.ForeignKey(Budget, on_delete=models.CASCADE, related_name='transactions')
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    transaction_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    description = models.TextField(blank=True, null=True)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                     related_name='processed_transactions')
    date_transaction = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.get_transaction_type_display()} — {self.amount} on {self.date_transaction.date()}"


# -------------------------
# ProjectExpense — receipts and expense tracking
# -------------------------
class ProjectExpense(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='expenses')
    expense_title = models.CharField(max_length=255)
    expense_amount = models.DecimalField(max_digits=18, decimal_places=2)
    expense_date = models.DateField(default=timezone.now)
    receipt_document = models.FileField(upload_to='project_receipts/', blank=True, null=True)
    remarks = models.TextField(blank=True, null=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='uploaded_expenses')
    date_created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.expense_title} — {self.expense_amount}"


# -------------------------
# ApprovalLog — audit trail for proposal reviews
# -------------------------
class ApprovalLog(models.Model):
    ACTION_CHOICES = (
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('revision_requested', 'Revision Requested'),
        ('for_review', 'For Review'),
    )

    proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE, related_name='approval_logs')
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                    related_name='approval_actions')
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    remarks = models.TextField(blank=True, null=True)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.proposal.title} — {self.get_action_display()} by {self.reviewed_by}"


# -------------------------
# SIGNALS to handle approval and budget deduction
# -------------------------
@receiver(pre_save, sender=Proposal)
def proposal_pre_save(sender, instance: Proposal, **kwargs):
    """
    Keep previous status to allow comparing in post_save.
    We'll store the previous status on the instance for later comparison.
    """
    if instance.pk:
        try:
            previous = Proposal.objects.get(pk=instance.pk)
            instance._previous_status = previous.status
            instance._previous_approved_amount = previous.approved_amount
        except Proposal.DoesNotExist:
            instance._previous_status = None
            instance._previous_approved_amount = None
    else:
        instance._previous_status = None
        instance._previous_approved_amount = None


@receiver(post_save, sender=Proposal)
def proposal_post_save(sender, instance: Proposal, created, **kwargs):
    """
    If a proposal status changed to 'approved', create a Project (if not exist),
    deduct from Budget, and create a BudgetTransaction. Use atomic transaction for safety.
    """

    # only proceed if status changed to 'approved'
    prev = getattr(instance, '_previous_status', None)
    if prev == 'approved':
        # already approved before — nothing to do
        return

    if instance.status != 'approved':
        return

    # At this point, proposal.status == 'approved' and previous was not 'approved'.
    # Determine approved amount: require that instance.approved_amount be set.
    approved_amt = instance.approved_amount
    if approved_amt is None:
        # If no approved_amount provided, fallback to proposed_amount
        approved_amt = instance.proposed_amount

    # Budget must be provided and active
    if not instance.budget:
        # you may want to raise or log — here we raise ValidationError to stop the change
        raise ValidationError("Cannot approve proposal without assigning a Budget (budget field).")

    budget = instance.budget

    with transaction.atomic():
        # Re-fetch budget with select_for_update to prevent race conditions
        budget = Budget.objects.select_for_update().get(pk=budget.pk)

        # Check sufficient funds
        if budget.remaining_amount < approved_amt:
            raise ValidationError("Insufficient funds in the selected budget to approve this proposal.")

        # Deduct budget
        budget.remaining_amount = (budget.remaining_amount - Decimal(approved_amt)).quantize(Decimal('0.01'))
        if budget.remaining_amount == Decimal('0.00'):
            budget.status = 'exhausted'
        budget.save(update_fields=['remaining_amount', 'status', 'date_updated'])

        # Create project if not existing
        project = None
        try:
            project = instance.project
        except Project.DoesNotExist:
            project = Project.objects.create(
                proposal=instance,
                project_title=instance.title,
                project_description=instance.description,
                approved_budget=approved_amt,
                budget=budget,
                project_leader=instance.submitted_by,
                status='ongoing',
                approval_date=timezone.now(),
            )

        # Log budget transaction
        BudgetTransaction.objects.create(
            budget=budget,
            project=project,
            transaction_type='deduction',
            amount=approved_amt,
            description=f"Auto-deduction for approved proposal (Proposal ID: {instance.pk})",
            processed_by=instance.submitted_by  # you may prefer the approver instead; depends on workflow
        )

        # Log approval action
        ApprovalLog.objects.create(
            proposal=instance,
            reviewed_by=instance.submitted_by,  # typically should be set to actual approver; set elsewhere as needed
            action='approved',
            remarks='Automatically logged on approval.'
        )

        # Update proposal.approved_amount (if it was None)
        if instance.approved_amount is None:
            instance.approved_amount = approved_amt
            instance.save(update_fields=['approved_amount'])






class Task(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    due_date = models.DateField()
    completion_date = models.DateField(blank=True, null=True)

    # GIS mapping fields (for K-D Tree + Haversine)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('delayed', 'Delayed'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    def __str__(self):
        return f"{self.title} - {self.project.title}"
