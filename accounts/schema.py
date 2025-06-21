import graphene
from graphene_django import DjangoObjectType
from graphene import ObjectType, List, Field
from django.contrib.auth.models import User
from django.db.models import Q
from .models import (
    UserProfile, PremiumTier, PremiumSubscription,
    OneTimePurchase, Like, Match, Message, UserProfileViewers,
    Favorite, ProfileBoost, UserPreferences, university_choices, basic_information_choices

)


class UserType(DjangoObjectType):
    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name",
                  "last_name", "is_active", "date_joined")


class UserProfileType(DjangoObjectType):
    is_premium = graphene.Boolean()
    premium_tier = graphene.String()
    can_swipe = graphene.Boolean()
    can_search = graphene.Boolean()
    days_remaining = graphene.Int()

    class Meta:
        model = UserProfile
        fields = "__all__"

    def resolve_is_premium(self, info):
        return self.is_premium

    def resolve_premium_tier(self, info):
        return self.premium_tier

    def resolve_can_swipe(self, info):
        return self.can_swipe()

    def resolve_can_search(self, info):
        return self.can_search()

    def resolve_days_remaining(self, info):
        if hasattr(self.user, 'premium_subscription'):
            return self.user.premium_subscription.days_remaining()
        return 0


class PremiumTierType(DjangoObjectType):
    class Meta:
        model = PremiumTier
        fields = "__all__"


class PremiumSubscriptionType(DjangoObjectType):
    is_active = graphene.Boolean()
    days_remaining = graphene.Int()

    class Meta:
        model = PremiumSubscription
        fields = "__all__"

    def resolve_is_active(self, info):
        return self.is_active

    def resolve_days_remaining(self, info):
        return self.days_remaining()


class OneTimePurchaseType(DjangoObjectType):
    class Meta:
        model = OneTimePurchase
        fields = "__all__"


class LikeType(DjangoObjectType):
    class Meta:
        model = Like
        fields = "__all__"


class MatchType(DjangoObjectType):
    class Meta:
        model = Match
        fields = "__all__"


class MessageType(DjangoObjectType):
    class Meta:
        model = Message
        fields = "__all__"


class FavoriteType(DjangoObjectType):
    class Meta:
        model = Favorite
        fields = "__all__"


class UserProfileViewersType(DjangoObjectType):
    class Meta:
        model = UserProfileViewers
        fields = "__all__"


class ProfileBoostType(DjangoObjectType):
    is_expired = graphene.Boolean()

    class Meta:
        model = ProfileBoost
        fields = "__all__"

    def resolve_is_expired(self, info):
        return self.is_expired


class UserPreferencesType(DjangoObjectType):
    class Meta:
        model = UserPreferences
        fields = "__all__"


class UserRegistrationInput(graphene.InputObjectType):
    username = graphene.String(required=True)
    email = graphene.String(required=True)
    password = graphene.String(required=True)
    university = graphene.String(required=True)
    gender = graphene.String(required=True)


class EmailVerificationInput(graphene.InputObjectType):
    email = graphene.String(required=True)
    otp = graphene.String(required=True)


class LoginInput(graphene.InputObjectType):
    username = graphene.String(required=True)
    password = graphene.String(required=True)


class UserProfileUpdateInput(graphene.InputObjectType):
    basic_information = graphene.String()
    passions = graphene.String()
    about_section = graphene.String()
    religion = graphene.String()
    lifestyle = graphene.String()
    politics = graphene.String()
    height = graphene.String()
    incognito_mode = graphene.Boolean()
    show_online_status = graphene.Boolean()


class SearchProfilesInput(graphene.InputObjectType):
    min_age = graphene.Int()
    max_age = graphene.Int()
    university = graphene.String()
    program = graphene.String()
    gender = graphene.String()
    # Premium filters
    religion = graphene.String()
    lifestyle = graphene.String()
    politics = graphene.String()
    min_height = graphene.String()
    max_height = graphene.String()


class SubscriptionInput(graphene.InputObjectType):
    tier_id = graphene.ID(required=True)
    billing_cycle = graphene.String(required=True)  # 'monthly' or 'annual'
    payment_method_id = graphene.String(required=True)  # Stripe payment method


class LikeUserInput(graphene.InputObjectType):
    user_id = graphene.ID(required=True)
    like_type = graphene.String()  # 'regular' or 'super'


class SendMessageInput(graphene.InputObjectType):
    recipient_id = graphene.ID(required=True)
    content = graphene.String(required=True)


class UserPreferencesInput(graphene.InputObjectType):
    min_age = graphene.Int()
    max_age = graphene.Int()
    preferred_gender = graphene.String()
    preferred_universities = graphene.List(graphene.String)
    preferred_programs = graphene.List(graphene.String)
    max_distance = graphene.Int()
    # Premium preferences
    preferred_height_min = graphene.String()
    preferred_height_max = graphene.String()
    preferred_religion = graphene.List(graphene.String)
    preferred_lifestyle = graphene.List(graphene.String)
    preferred_politics = graphene.List(graphene.String)

# Queries (replace API views for GET requests)


class Query(ObjectType):
    # User queries
    current_user = Field(UserType)
    user_profile = Field(UserProfileType)
    user_by_id = Field(UserType, id=graphene.ID())

    # Search and discovery
    search_profiles = List(UserProfileType, filters=SearchProfilesInput())
    discover_profiles = List(UserProfileType, limit=graphene.Int())

    # Premium queries
    premium_tiers = List(PremiumTierType)
    my_subscription = Field(PremiumSubscriptionType)
    my_purchases = List(OneTimePurchaseType)

    # Social features
    my_matches = List(MatchType)
    my_likes_given = List(LikeType)
    my_likes_received = List(LikeType)
    who_liked_me = List(LikeType)  # Premium feature

    # Messages
    conversations = List(MessageType)
    conversation_with = List(MessageType, user_id=graphene.ID())

    # Profile interactions
    my_favorites = List(FavoriteType)
    profile_viewers = List(UserProfileViewersType)
    who_viewed_me = List(UserProfileViewersType)

    # User preferences
    my_preferences = Field(UserPreferencesType)

    # Choices for frontend
    university_choices = List(graphene.List(graphene.String))
    program_choices = List(graphene.List(graphene.String))

    def resolve_current_user(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user
        return None

    def resolve_user_profile(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.profile
        return None

    def resolve_user_by_id(self, info, id):
        try:
            return User.objects.get(pk=id)
        except User.DoesNotExist:
            return None

    def resolve_search_profiles(self, info, filters=None):
        user = info.context.user
        if not user.is_authenticated:
            return []

        # Check if user can search
        profile = user.profile
        if not profile.can_search():
            raise Exception(
                "Daily search limit reached. Upgrade to premium for unlimited searches.")

        queryset = UserProfile.objects.exclude(user=user)

        if filters:
            if filters.get('min_age'):
                # You'll need to add age calculation logic
                pass
            if filters.get('university'):
                queryset = queryset.filter(university=filters['university'])
            if filters.get('gender'):
                queryset = queryset.filter(gender=filters['gender'])

            # Premium filters
            if filters.get('religion') and profile.is_premium:
                queryset = queryset.filter(religion=filters['religion'])
            if filters.get('lifestyle') and profile.is_premium:
                queryset = queryset.filter(lifestyle=filters['lifestyle'])

        # Increment search count for free users
        if not profile.is_premium:
            profile.daily_searches_count += 1
            profile.save()

        return queryset[:50]  # Limit results

    def resolve_discover_profiles(self, info, limit=10):
        user = info.context.user
        if not user.is_authenticated:
            return []

        # Exclude already liked/viewed users
        excluded_ids = Like.objects.filter(
            liker=user).values_list('liked_user_id', flat=True)

        return UserProfile.objects.exclude(
            user__in=list(excluded_ids) + [user.id]
        ).order_by('?')[:limit]

    def resolve_premium_tiers(self, info):
        return PremiumTier.objects.filter(is_active=True)

    def resolve_my_subscription(self, info):
        user = info.context.user
        if user.is_authenticated and hasattr(user, 'premium_subscription'):
            return user.premium_subscription
        return None

    def resolve_my_purchases(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.purchases.all()
        return []

    def resolve_my_matches(self, info):
        user = info.context.user
        if user.is_authenticated:
            return Match.objects.filter(
                Q(user1=user) | Q(user2=user),
                is_active=True
            )
        return []

    def resolve_my_likes_given(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.given_likes.all()
        return []

    def resolve_my_likes_received(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.received_likes.all()
        return []

    def resolve_who_liked_me(self, info):
        user = info.context.user
        if not user.is_authenticated:
            return []

        # Premium feature - show who liked you
        if not user.profile.is_premium:
            raise Exception(
                "This is a premium feature. Upgrade to see who liked you.")

        return user.received_likes.filter(is_match=False)

    def resolve_conversations(self, info):
        user = info.context.user
        if user.is_authenticated:
            return Message.objects.filter(
                Q(sender=user) | Q(recipient=user)
            ).order_by('-timestamp')
        return []

    def resolve_conversation_with(self, info, user_id):
        user = info.context.user
        if user.is_authenticated:
            return Message.objects.filter(
                Q(sender=user, recipient_id=user_id) |
                Q(sender_id=user_id, recipient=user)
            ).order_by('timestamp')
        return []

    def resolve_my_favorites(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.favorites.all()
        return []

    def resolve_profile_viewers(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.viewed_profiles.all()
        return []

    def resolve_who_viewed_me(self, info):
        user = info.context.user
        if user.is_authenticated:
            return user.viewed_by.all()
        return []

    def resolve_my_preferences(self, info):
        user = info.context.user
        if user.is_authenticated:
            preferences, created = UserPreferences.objects.get_or_create(
                user=user)
            return preferences
        return None

    def resolve_university_choices(self, info):
        return [[choice[0], choice[1]] for choice in university_choices]

    def resolve_program_choices(self, info):
        return [[choice[0], choice[1]] for choice in basic_information_choices['Program']]
