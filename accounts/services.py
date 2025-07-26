# services.py - Business Logic Services for Flirts Dating Platform

from django.contrib.auth.models import User
from django.db.models import Q, Exists, OuterRef
from django.utils import timezone
from django.conf import settings
from datetime import timedelta, date
import stripe
import random
import math
from typing import List, Optional, Dict, Any
from django.core.mail import send_mail

from .models import (
    UserProfile, Like, Match, Message, PremiumSubscription, PremiumTier,
    ProfileBoost, UserPreferences, SwipeHistory, UserLocation, Notification,
    Interest, UserInterest, Photo
)

# Initialize Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY


class EmailService:
    @staticmethod
    def send_verification_email(user: User) -> bool:
        """Send email verification OTP to user"""
        from django.core.mail import send_mail
        from .models import EmailVerification
        import random
        import string

        otp = ''.join(random.choices(string.digits, k=6))

        # Create or update email verification
        verification, created = EmailVerification.objects.get_or_create(
            user=user,
            defaults={'otp': otp}
        )
        if not created:
            verification.otp = otp
            verification.created_at = timezone.now()
            verification.save()

        try:
            send_mail(
                subject='Flirts - Verify Your Email',
                message=f'''
                Welcome to Flirts! 🎉
                
                Your verification code is: {otp}
                
                This code will expire in 5 minutes.
                
                If you didn't create an account, please ignore this email.
                ''',
                from_email=settings.EMAIL_HOST_USER,
                recipient_list=[user.email],
                fail_silently=False
            )
            return True
        except Exception as e:
            print(f"Email sending failed: {e}")
            return False

    @staticmethod
    def send_match_notification(user1: User, user2: User) -> bool:
        """Send match notification email"""
        try:
            # Send to both users
            for user, other_user in [(user1, user2), (user2, user1)]:
                send_mail(
                    subject="It's a Match! 💕",
                    message=f'''
                    Congratulations! You and {other_user.username} liked each other.
                    
                    Start your conversation now on Flirts!
                    ''',
                    from_email=settings.EMAIL_HOST_USER,
                    recipient_list=[user.email],
                    fail_silently=True
                )
            return True
        except Exception as e:
            print(f"Match notification failed: {e}")
            return False


class MatchingService:
    @staticmethod
    def get_potential_matches(user: User, limit: int = 20) -> List[User]:
        """Get potential matches for user based on preferences and filters"""
        user_profile = user.profile
        preferences = getattr(user, 'preferences', None)

        # Base queryset - exclude self and already swiped users
        queryset = User.objects.select_related('profile').exclude(id=user.id)

        # Exclude users already swiped on
        swiped_user_ids = SwipeHistory.objects.filter(
            user=user).values_list('swiped_user_id', flat=True)
        queryset = queryset.exclude(id__in=swiped_user_ids)

        # Apply user preferences if they exist
        if preferences:
            # Gender preference
            if preferences.interested_in != 'both':
                queryset = queryset.filter(
                    profile__gender=preferences.interested_in)

            # Age range
            queryset = queryset.filter(
                profile__age__gte=preferences.min_age,
                profile__age__lte=preferences.max_age
            )

        # Exclude users who don't want to be shown
        queryset = queryset.filter(
            profile__show_me_on_app=True
        ).exclude(
            profile__incognito_mode=True
        )

        # Prioritize users with similar interests
        queryset = queryset.annotate(
            has_mutual_interests=Exists(
                UserInterest.objects.filter(
                    user=OuterRef('pk'),
                    interest__in=UserInterest.objects.filter(
                        user=user).values('interest')
                )
            )
        ).order_by('-has_mutual_interests', '?')  # Random order with mutual interests first

        return list(queryset[:limit])

    @staticmethod
    def create_like(liker: User, liked_user: User, like_type: str = 'regular') -> tuple[Like, bool]:
        """Create a like and check for match"""
        like, created = Like.objects.get_or_create(
            liker=liker,
            liked_user=liked_user,
            defaults={'like_type': like_type}
        )

        is_match = False
        if created:
            # Check for mutual like
            mutual_like = Like.objects.filter(
                liker=liked_user,
                liked_user=liker
            ).first()

            if mutual_like:
                # Create match
                match = MatchingService.create_match(liker, liked_user)

                # Update likes to reflect match
                like.is_match = True
                mutual_like.is_match = True
                like.save()
                mutual_like.save()

                is_match = True

                # Send notifications
                NotificationService.create_match_notification(
                    liker, liked_user)
                EmailService.send_match_notification(liker, liked_user)

        return like, is_match

    @staticmethod
    def create_match(user1: User, user2: User) -> Match:
        """Create a match between two users"""
        # Ensure consistent ordering (smaller ID first)
        if user1.id > user2.id:
            user1, user2 = user2, user1

        match, created = Match.objects.get_or_create(
            user1=user1,
            user2=user2,
            defaults={'is_active': True}
        )

        return match

    @staticmethod
    def are_matched(user1: User, user2: User) -> bool:
        """Check if two users are matched"""
        return Match.objects.filter(
            Q(user1=user1, user2=user2) | Q(user1=user2, user2=user1),
            is_active=True
        ).exists()

    @staticmethod
    def get_user_matches(user: User) -> List[Match]:
        """Get all active matches for a user"""
        return Match.objects.filter(
            Q(user1=user) | Q(user2=user),
            is_active=True
        ).select_related('user1__profile', 'user2__profile').order_by('-created_at')

    @staticmethod
    def get_user_conversations(user: User) -> List[Dict[str, Any]]:
        """Get conversation data for user's matches"""
        matches = MatchingService.get_user_matches(user)
        conversations = []

        for match in matches:
            other_user = match.user2 if match.user1 == user else match.user1

            # Get last message
            last_message = Message.objects.filter(
                Q(sender=user, recipient=other_user) | Q(
                    sender=other_user, recipient=user)
            ).order_by('-timestamp').first()

            # Get unread count
            unread_count = Message.objects.filter(
                sender=other_user,
                recipient=user,
                is_read=False
            ).count()

            conversations.append({
                'match_id': match.id,
                'other_user': {
                    'id': other_user.id,
                    'username': other_user.username,
                    'profile_picture': other_user.profile.profile_picture.url if other_user.profile.profile_picture else None,
                    'age': other_user.profile.age,
                },
                'last_message': {
                    'content': last_message.content if last_message else None,
                    'timestamp': last_message.timestamp if last_message else match.created_at,
                    'is_from_me': last_message.sender == user if last_message else False,
                } if last_message else None,
                'unread_count': unread_count,
                'match_date': match.created_at,
            })

        # Sort by last message timestamp
        conversations.sort(key=lambda x: x['last_message']['timestamp']
                           if x['last_message'] else x['match_date'], reverse=True)
        return conversations

    @staticmethod
    def calculate_compatibility_score(user1: User, user2: User) -> int:
        """Calculate compatibility percentage between two users"""
        score = 0
        total_factors = 0

        # Age compatibility (closer ages = higher score)
        age_diff = abs(user1.profile.age - user2.profile.age)
        # Lose 5 points per year difference
        age_score = max(0, 100 - (age_diff * 5))
        score += age_score
        total_factors += 1

        # University compatibility
        if user1.profile.university == user2.profile.university:
            score += 100
        else:
            score += 60  # Different universities still get some points
        total_factors += 1

        # Interest compatibility
        user1_interests = set(UserInterest.objects.filter(
            user=user1).values_list('interest_id', flat=True))
        user2_interests = set(UserInterest.objects.filter(
            user=user2).values_list('interest_id', flat=True))

        if user1_interests and user2_interests:
            common_interests = len(user1_interests & user2_interests)
            total_interests = len(user1_interests | user2_interests)
            interest_score = (common_interests / total_interests) * \
                100 if total_interests > 0 else 50
            score += interest_score
            total_factors += 1

        return int(score / total_factors) if total_factors > 0 else 75


class PaymentService:
    @staticmethod
    def create_stripe_customer(user: User) -> str:
        """Create Stripe customer for user"""
        try:
            customer = stripe.Customer.create(
                email=user.email,
                name=user.username,
                metadata={'user_id': user.id}
            )

            # Store customer ID in user profile
            user.profile.stripe_customer_id = customer.id
            user.profile.save()

            return customer.id
        except Exception as e:
            raise Exception(f"Failed to create Stripe customer: {str(e)}")

    @staticmethod
    def create_subscription(user: User, tier_id: int, payment_method_id: str, billing_cycle: str) -> PremiumSubscription:
        """Create premium subscription for user"""
        try:
            tier = PremiumTier.objects.get(id=tier_id)

            # Get or create Stripe customer
            if not hasattr(user.profile, 'stripe_customer_id') or not user.profile.stripe_customer_id:
                customer_id = PaymentService.create_stripe_customer(user)
            else:
                customer_id = user.profile.stripe_customer_id

            # Calculate price
            price = tier.monthly_price if billing_cycle == 'monthly' else tier.annual_price

            # Create Stripe subscription
            stripe_subscription = stripe.Subscription.create(
                customer=customer_id,
                items=[{
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {'name': f'{tier.name} - {billing_cycle.title()}'},
                        'unit_amount': int(price * 100),  # Convert to cents
                        'recurring': {'interval': billing_cycle}
                    }
                }],
                default_payment_method=payment_method_id,
                expand=['latest_invoice.payment_intent']
            )

            # Calculate end date
            if billing_cycle == 'monthly':
                end_date = timezone.now() + timedelta(days=30)
            else:
                end_date = timezone.now() + timedelta(days=365)

            # Create or update subscription
            subscription, created = PremiumSubscription.objects.update_or_create(
                user=user,
                defaults={
                    'tier': tier,
                    'billing_cycle': billing_cycle,
                    'status': 'active',
                    'end_date': end_date,
                    'stripe_subscription_id': stripe_subscription.id
                }
            )

            # Update user premium features
            PaymentService.activate_premium_features(user)

            return subscription

        except Exception as e:
            raise Exception(f"Failed to create subscription: {str(e)}")

    @staticmethod
    def activate_premium_features(user: User):
        """Activate premium features for user"""
        profile = user.profile

        # Reset daily limits with premium benefits
        profile.super_likes_remaining = 5  # Premium users get more super likes
        profile.boosts_remaining = 1  # Premium users get boosts
        profile.save()

    @staticmethod
    def cancel_subscription(user: User) -> bool:
        """Cancel user's premium subscription"""
        try:
            subscription = user.premium_subscription

            if subscription.stripe_subscription_id:
                # Cancel at period end in Stripe
                stripe.Subscription.modify(
                    subscription.stripe_subscription_id,
                    cancel_at_period_end=True
                )

            subscription.auto_renew = False
            subscription.save()

            return True
        except Exception as e:
            print(f"Failed to cancel subscription: {e}")
            return False


class NotificationService:
    @staticmethod
    def create_notification(user: User, type: str, title: str, message: str, data: Dict = None) -> Notification:
        """Create a notification for user"""
        return Notification.objects.create(
            user=user,
            type=type,
            title=title,
            message=message,
            data=data or {}
        )

    @staticmethod
    def create_match_notification(user1: User, user2: User):
        """Create match notifications for both users"""
        NotificationService.create_notification(
            user=user1,
            type='match',
            title="It's a Match! 💕",
            message=f"You and {user2.username} liked each other!",
            data={'other_user_id': user2.id}
        )

        NotificationService.create_notification(
            user=user2,
            type='match',
            title="It's a Match! 💕",
            message=f"You and {user1.username} liked each other!",
            data={'other_user_id': user1.id}
        )

    @staticmethod
    def create_like_notification(liker: User, liked_user: User, like_type: str):
        """Create like notification"""
        title = "Someone Super Liked You! ⭐" if like_type == 'super' else "Someone Liked You! 💖"
        message = f"{liker.username} {'super ' if like_type == 'super' else ''}liked your profile!"

        NotificationService.create_notification(
            user=liked_user,
            type='super_like' if like_type == 'super' else 'like',
            title=title,
            message=message,
            data={'liker_id': liker.id}
        )

    @staticmethod
    def create_message_notification(sender: User, recipient: User, message_content: str):
        """Create message notification"""
        preview = message_content[:50] + \
            '...' if len(message_content) > 50 else message_content

        NotificationService.create_notification(
            user=recipient,
            type='message',
            title=f"Message from {sender.username}",
            message=preview,
            data={'sender_id': sender.id}
        )


class ProfileService:
    @staticmethod
    def boost_profile(user: User) -> ProfileBoost:
        """Boost user's profile for 30 minutes"""
        # Check if user can boost
        if not user.profile.is_premium and user.profile.boosts_remaining <= 0:
            raise Exception("No boosts remaining")

        # Check for active boost
        active_boost = ProfileBoost.objects.filter(
            user=user,
            end_time__gt=timezone.now(),
            is_active=True
        ).first()

        if active_boost:
            raise Exception("Profile boost already active")

        # Create boost
        boost = ProfileBoost.objects.create(
            user=user,
            end_time=timezone.now() + timedelta(minutes=30)
        )

        # Decrement boosts for non-premium users
        if not user.profile.is_premium:
            user.profile.boosts_remaining = max(
                0, user.profile.boosts_remaining - 1)
            user.profile.save()

        return boost

    @staticmethod
    def update_location(user: User, latitude: float, longitude: float, city: str = "", country: str = ""):
        """Update user's location"""
        location, created = UserLocation.objects.update_or_create(
            user=user,
            defaults={
                'latitude': latitude,
                'longitude': longitude,
                'city': city,
                'country': country,
                'last_updated': timezone.now()
            }
        )
        return location
        """Update user's location"""
        from .models import UserLocation

        location, created = UserLocation.objects.get_or_create(
            user=user,
            defaults={
                'latitude': latitude,
                'longitude': longitude,
                'city': city,
                'country': country
            }
        )

        if not created:
            location.latitude = latitude
            location.longitude = longitude
            location.city = city
            location.country = country
            location.save()

    @staticmethod
    def calculate_distance(user1: User, user2: User) -> Optional[float]:
        """Calculate distance between two users in kilometers"""
        try:
            loc1 = user1.location
            loc2 = user2.location

            if not (loc1.latitude and loc1.longitude and loc2.latitude and loc2.longitude):
                return None

            # Haversine formula
            lat1, lon1 = float(loc1.latitude), float(loc1.longitude)
            lat2, lon2 = float(loc2.latitude), float(loc2.longitude)

            R = 6371  # Earth's radius in kilometers

            dlat = math.radians(lat2 - lat1)
            dlon = math.radians(lon2 - lon1)

            a = (math.sin(dlat/2)**2 +
                 math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
                 math.sin(dlon/2)**2)

            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
            distance = R * c

            return round(distance, 1)

        except:
            return None


class SwipeService:
    @staticmethod
    def record_swipe(user: User, swiped_user: User, action: str):
        """Record user's swipe action"""
        SwipeHistory.objects.get_or_create(
            user=user,
            swiped_user=swiped_user,
            defaults={'action': action}
        )

    @staticmethod
    def can_user_swipe(user: User) -> tuple[bool, str]:
        """Check if user can perform more swipes"""
        profile = user.profile

        # Reset daily count if it's a new day
        if profile.last_swipe_reset < date.today():
            profile.daily_swipes_count = 0
            profile.last_swipe_reset = date.today()
            profile.save()

        # Premium users have unlimited swipes
        if profile.is_premium:
            return True, "unlimited"

        # Free users limited to 50 swipes per day
        if profile.daily_swipes_count >= 50:
            return False, "Daily swipe limit reached. Upgrade to premium for unlimited swipes."

        remaining = 50 - profile.daily_swipes_count
        return True, f"{remaining} swipes remaining today"

    @staticmethod
    def increment_swipe_count(user: User):
        """Increment user's daily swipe count"""
        if not user.profile.is_premium:
            user.profile.daily_swipes_count += 1
            user.profile.save()
