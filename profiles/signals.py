from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from profiles.models import ProfileVerificationRequest, UserProfile


@receiver(post_save, sender=ProfileVerificationRequest)
def sync_profile_verification(sender, instance, created, **kwargs):
    """
    Ensure the user profile reflects the latest verification status.
    Approval marks the profile as verified, while rejection removes the badge
    unless another approved request or active purchase exists.
    """

    profile = getattr(instance.user, "profile", None)
    if not profile:
        return

    if instance.status == "approved":
        updates = {"is_verified": True}
        if not profile.verification_date:
            updates["verification_date"] = timezone.now()
        UserProfile.objects.filter(pk=profile.pk).update(**updates)
        return

    if instance.status != "rejected":
        return

    has_other_approved = (
        instance.user.verification_requests.filter(status="approved")
        .exclude(pk=instance.pk)
        .exists()
    )

    has_active_badge_purchase = instance.user.purchases.filter(
        purchase_type="verification_badge", is_active=True
    ).exists()

    if not has_other_approved and not has_active_badge_purchase:
        UserProfile.objects.filter(pk=profile.pk).update(
            is_verified=False, verification_date=None
        )
