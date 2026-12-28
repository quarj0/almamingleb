# Alma Mingle backend

Django API for the campus room. Accounts, profiles, mutual chat, plans, circles, reports, and Paystack stay here. The old Flirts coin shop is still in the tree and is not used by the new room.

Paystack charges Alma Plus at GHS 29 (2900 pesewas) and Alma Premium at GHS 59 (5900 pesewas), in GHS, by mobile money or card. The plan turns on only after a signed `charge.success` webhook. A repeated webhook does not add a second month.

## Room API

All routes are under `/api/room/`. Send `Authorization: Bearer <access>` except join, login, and the webhook.

| Method | Path | What it does |
|---|---|---|
| POST | `/api/room/join/` | Create an 18+ account and return tokens |
| POST | `/api/room/login/` | Username or email, plus password |
| GET, PATCH | `/api/room/me/` | Profile and onboarding |
| GET | `/api/room/people/` | Onboarded students, excluding blocks |
| POST | `/api/room/people/<id>/choice/` | `like`, `pass`, or `super` |
| POST | `/api/room/people/<id>/block/` | Block |
| POST | `/api/room/people/<id>/report/` | Report, keep a text copy, and block |
| GET | `/api/room/reports/` | Copies kept for the signed-in student |
| GET, POST | `/api/room/messages/` | Mutual chat. Eight messages a minute |
| GET, POST | `/api/room/plans/` | List plans, or host one |
| POST | `/api/room/plans/<id>/going/` | I'll be there |
| GET, POST | `/api/room/circles/` | List circles, or start one |
| POST | `/api/room/circles/<id>/join/` | Join or leave |
| POST | `/api/room/checkout/` | Start Paystack. Body: `{ "plan": "plus" \| "premium", "phone": "024…" }` |
| POST | `/api/room/paystack/webhook/` | Paystack signature, `x-paystack-signature` |

Set `PAYSTACK_SECRET_KEY` and point the Paystack webhook at `https://<host>/api/room/paystack/webhook/`.

# Flirts - University Networking Website

Flirts is a university connection-like website designed to connect students within the same or outside university community. It facilitates social interactions, collaboration, and networking among university students.

![Flirts Logo](link_to_logo_image)

## Features

- **User Registration and Authentication**:

  - Secure registration and login using authentication system.
  - Email verification and password reset functionalities.

- **settings.AUTH_USER_MODEL Profiles**:

  - Detailed user profiles with information such as age, university, program, interests, etc.
  - Profile pictures and bio sections.

- **Matchmaking**:

  - Algorithms for suggesting potential matches based on user preferences and profile data.

- **Messaging**:

  - Real-time messaging between users.
  - End-to-end encryption for message privacy.

- **Search and Filtering**:

  - Search for other users based on criteria like age, university name, program, interests, etc.
  - Advanced filtering options to find specific matches.

- **Favorites and Views**:
  - Mark favorite profiles and view profiles that have visited your profile.

## Technologies Used

- **Backend**:

  - Django: Web framework for building the backend.
  - Django REST Framework: API framework for building RESTful APIs.
  - Django Channels: Handling WebSocket connections for real-time messaging.

- **Frontend**:

  - HTML, CSS, JavaScript: Frontend development.
  - React: JavaScript library for building user interfaces (if applicable).

- **Database**:

  - Postgresql: Database management system.

- **Security**:
  - Encryption: End-to-end encryption for messaging.
  - Authentication: Secure user authentication and authorization.

## Getting Started

### Prerequisites

- Python 3.x
- Django
- Postgresql
- Node.js and npm (if using React or frontend framework)

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/quarj0/almamingleb.git
   cd almamingleb
   ```

2. **Setup Virtual Environment**

   ```bash
   python -m venv env
   source env/bin/activate  # On Windows use `env\Scripts\activate`
   ```

3. **Install Dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Database Setup**

   - Create a PostgreSQL database.
   - Update database settings in `settings.py`.

5. **Run Migrations**

   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

6. **Start the Development Server**

   ```bash
   python manage.py runserver
   ```

7. **Access the Application**

   Open your web browser and go to `http://localhost:8000`.

### Contributing

1. Fork the repository and clone it locally.
2. Create a new branch for your feature or bug fix.
3. Make changes and test thoroughly.
4. Push to your fork and submit a pull request.

### License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

### Authors

- Owusu Ansah

### Acknowledgments

- Mention any contributors, libraries, or resources you used.

### API Documentation

## Flirts - University connectionWebsite API Endpoints

This document outlines the API endpoints available in the Flirts project.

## Endpoints

### 1. settings.AUTH_USER_MODEL Registration

- **Endpoint:** `account/register/`
- **Method:** POST
- **Description:** Register a new user with username, email, password, university, and gender.
- **View Class:** `UserRegistrationView`
- **Usage:** Send a POST request with user details to register a new account.

### 2. Verify Email

- **Endpoint:** `account/verify/email/`
- **Method:** POST
- **Description:** Verify user's email using OTP (one-time password).
- **View Class:** `VerifyEmailView`
- **Usage:** Send a POST request with OTP to verify the user's email.

### 3. settings.AUTH_USER_MODEL Login

- **Endpoint:** `account/login/`
- **Method:** POST
- **Description:** Authenticate and login a user based on username and password.
- **View Class:** `LoginView`
- **Usage:** Send a POST request with username and password to authenticate and receive a token for subsequent requests.

### 4. Password Reset Request

- **Endpoint:** `account/password/reset6/`
- **Method:** POST
- **Description:** Initiate a password reset request by providing the user's email.
- **View Class:** `PasswordResetView`
- **Usage:** Send a POST request with the user's email to receive a password reset link.

### 5. Password Reset Confirmation

- **Endpoint:** `account/password/reset/confirm/<uidb64>/<token>/`
- **Method:** POST
- **Description:** Confirm password reset using the link sent via email.
- **View Class:** `PasswordResetConfirmView`
- **Usage:** Send a POST request with new password and confirmation details.

### 6. Change Password

- **Endpoint:** `account/change/password/`
- **Method:** PUT
- **Description:** Change user's password after authentication.
- **View Class:** `CustomChangePasswordView`
- **Usage:** Send a PUT request with current password, new password, and confirmation.

### 7. View settings.AUTH_USER_MODEL Profile

- **Endpoint:** `account/view/profile`
- **Method:** GET
- **Description:** Retrieve and view authenticated user's profile information.
- **View Class:** `UserProfileView`
- **Usage:** Send a GET request to retrieve the user's profile.

### 8. List Profile Views

- **Endpoint:** `account/view/profile/list`
- **Method:** GET
- **Description:** Retrieve a list of profiles that have been viewed by the authenticated user.
- **View Class:** `ProfileViewList`
- **Usage:** Send a GET request to retrieve the list of viewed profiles.

### 9. List Favorite Profiles

- **Endpoint:** `account/favorite/list`
- **Method:** GET
- **Description:** Retrieve a list of profiles marked as favorites by the authenticated user.
- **View Class:** `FavoriteList`
- **Usage:** Send a GET request to retrieve the list of favorite profiles.

### 10. Favorite Profile Detail

- **Endpoint:** `account/favorite-detail/<int:pk>`
- **Method:** GET, PUT, DELETE
- **Description:** Retrieve, update, or delete details of a specific favorite profile.
- **View Class:** `FavoriteDetail`
- **Usage:** Send GET, PUT, or DELETE request with profile ID (`pk`) to perform respective operations.

### 11. List Messages

- **Endpoint:** `account/message/list`
- **Method:** GET
- **Description:** Retrieve a list of messages exchanged by the authenticated user.
- **View Class:** `MessageListView`
- **Usage:** Send a GET request to retrieve the list of messages.

### 12. Delete Account

- **Endpoint:** `account/delete/`
- **Method:** POST
- **Description:** Delete authenticated user's account after confirming password.
- **View Class:** `DeleteAccountView`
- **Usage:** Send a POST request with password confirmation to delete the account.

### 13. Search Profiles

- **Endpoint:** `account/search/`
- **Method:** POST
- **Description:** Search user profiles based on age, university name, program, and username.
- **Function:** `search`
- **Usage:** Send a POST request with search criteria to retrieve matching profiles.

### 14. Discover (with Advanced Filters)

- Endpoint: `/profile/discover/`
- Method: GET
- Description: Returns potential matches. Supports optional premium-only query parameters:
  - `program`: text match against program/basic information
  - `university`: text match against university
  - `interests`: comma-separated interest names, e.g. `music,coding`
  - `level`: text match against level/basic information
- Notes: If advanced filters are provided and the user lacks the feature, the endpoint returns 403 with `upgrade_required`.

### 15. Likes & Viewers

- Endpoint: `/profile/viewers/`
- Method: GET
- Description: List who has viewed/liked your profile (premium-gated).

### 16. Favourites

- Endpoint: `/account/favorites/`
- Methods: GET, POST, DELETE
- Description: Manage favorite profiles. Listing is premium-gated and cached per user.

### 17. Messaging Read Receipts

- Endpoint: `/messaging/messages/mark_read/`
- Method: POST
- Body: `{ "user_id": <other_user_id> }`
- Description: Marks all messages from the other user as read. If the requester has read-receipts, a `read_receipt` notification is sent to the other user.

### 18. Themes

- Endpoints:
  - `GET /profile/themes/` — list themes (premium users see all)
  - `GET /profile/themes/me/` — get current theme
  - `PUT /profile/themes/me/` — update selected theme and optional custom colors (premium required for custom colors)

## Seeding Premium tiers and Coin packages

If your Premium page shows no plans or the Wallet has no coin packs, seed defaults:

1. Activate your virtualenv and ensure migrations are applied
2. Run: `python manage.py seed_payment_data`
3. Verify:
   - `GET /premium/` returns `tiers: [...]`
   - `GET /payment/coin-packages/` returns a non-empty list

You can edit tiers and packages later via admin or directly in the DB.
