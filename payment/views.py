import hashlib
import hmac
import requests
from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from .models import Payment
from .serializers import PaymentSerializer
import uuid
from accounts.models import UserProfile

@api_view(['POST'])
def initiate_payment(request):
    serializer = PaymentSerializer(data=request.data)
    if serializer.is_valid():
        amount = serializer.validated_data['amount']
        email = serializer.validated_data['email']
        reference = str(uuid.uuid4())  # Generate a unique reference
        payment = Payment.objects.create(
            amount=amount, reference=reference, status='initiated')

        headers = {
            'Authorization': f'Bearer {settings.PAYSTACK_SECRET_KEY}',
            'Content-Type': 'application/json',
        }

        payload = {
            "email": email,
            "amount": int(amount * 100),  # Paystack expects amount in kobo
            "reference": reference
        }

        response = requests.post(
            f'{settings.PAYSTACK_API_BASE_URL}/transaction/initialize', json=payload, headers=headers)

        if response.status_code == 200:
            response_data = response.json()
            if response_data['status']:
                payment.status = 'pending'
                payment.save()
                return Response({"authorization_url": response_data['data']['authorization_url']}, status=status.HTTP_200_OK)
            else:
                payment.status = 'failed'
                payment.save()
                return Response(response_data, status=status.HTTP_400_BAD_REQUEST)
        else:
            payment.status = 'failed'
            payment.save()
            return Response(response.json(), status=response.status_code)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def payment_webhook(request):
    # Verify webhook signature
    signature = request.headers.get('x-paystack-signature')
    secret = bytes(settings.PAYSTACK_SECRET_KEY, 'utf-8')
    payload = request.body
    expected_signature = hmac.new(secret, payload, hashlib.sha512).hexdigest()

    if signature != expected_signature:
        return Response(status=status.HTTP_400_BAD_REQUEST)

    event = request.data['event']
    data = request.data['data']
    reference = data['reference']

    try:
        payment = Payment.objects.get(reference=reference)
        user_profile = UserProfile.objects.get(user=payment.user)
        if event == 'charge.success':
            # Assume `amount` field in Payment represents the number of coins purchased
            user_profile.usercoins += payment.amount
            payment.status = 'completed'
        else:
            payment.status = 'failed'
        payment.save()
        user_profile.save()
        return Response(status=status.HTTP_200_OK)
    except Payment.DoesNotExist:
        return Response({"error": "Payment not found"}, status=status.HTTP_404_NOT_FOUND)
    except UserProfile.DoesNotExist:
        return Response({"error": "User profile not found"}, status=status.HTTP_404_NOT_FOUND)
