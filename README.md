
# Flirts - University Dating Website

Flirts is a university dating website designed to connect students within the same university community. It facilitates social interactions, dating, and networking among university students.

![Flirts Logo](link_to_logo_image)

## Features

- **User Registration and Authentication**:
  - Secure registration and login using Django authentication system.
  - Email verification and password reset functionalities.

- **User Profiles**:
  - Detailed user profiles with information such as age, university, program, interests, etc.
  - Profile pictures and bio sections.

- **Matchmaking**:
  - Algorithms for suggesting potential matches based on user preferences and profile data.

- **Messaging**:
  - Real-time messaging between users using Django Channels.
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
  - PostgreSQL: Database management system.

- **Security**:
  - Encryption: End-to-end encryption for messaging.
  - Authentication: Secure user authentication and authorization.

## Getting Started

### Prerequisites

- Python 3.x
- Django
- PostgreSQL
- Node.js and npm (if using React or frontend framework)

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/your_username/flirts.git
   cd flirts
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


# Flirts - University Dating Website API Endpoints

This document outlines the API endpoints available in the Flirts project.

## Endpoints

### 1. User Registration

- **Endpoint:** `/api/register`
- **Method:** POST
- **Description:** Register a new user with username, email, password, university, and gender.
- **View Class:** `UserRegistrationView`
- **Usage:** Send a POST request with user details to register a new account.

### 2. Verify Email

- **Endpoint:** `/api/verify/email`
- **Method:** POST
- **Description:** Verify user's email using OTP (one-time password).
- **View Class:** `VerifyEmailView`
- **Usage:** Send a POST request with OTP to verify the user's email.

### 3. User Login

- **Endpoint:** `/api/login`
- **Method:** POST
- **Description:** Authenticate and login a user based on username and password.
- **View Class:** `LoginView`
- **Usage:** Send a POST request with username and password to authenticate and receive a token for subsequent requests.

### 4. Password Reset Request

- **Endpoint:** `/api/password/reset`
- **Method:** POST
- **Description:** Initiate a password reset request by providing the user's email.
- **View Class:** `PasswordResetView`
- **Usage:** Send a POST request with the user's email to receive a password reset link.

### 5. Password Reset Confirmation

- **Endpoint:** `/api/password/reset/confirm/<uidb64>/<token>/`
- **Method:** POST
- **Description:** Confirm password reset using the link sent via email.
- **View Class:** `PasswordResetConfirmView`
- **Usage:** Send a POST request with new password and confirmation details.

### 6. Change Password

- **Endpoint:** `/api/change/password`
- **Method:** PUT
- **Description:** Change user's password after authentication.
- **View Class:** `CustomChangePasswordView`
- **Usage:** Send a PUT request with current password, new password, and confirmation.

### 7. View User Profile

- **Endpoint:** `/api/account/view/profile`
- **Method:** GET
- **Description:** Retrieve and view authenticated user's profile information.
- **View Class:** `UserProfileView`
- **Usage:** Send a GET request to retrieve the user's profile.

### 8. List Profile Views

- **Endpoint:** `/api/account/view/profile/list`
- **Method:** GET
- **Description:** Retrieve a list of profiles that have been viewed by the authenticated user.
- **View Class:** `ProfileViewList`
- **Usage:** Send a GET request to retrieve the list of viewed profiles.

### 9. List Favorite Profiles

- **Endpoint:** `/api/favorite/list`
- **Method:** GET
- **Description:** Retrieve a list of profiles marked as favorites by the authenticated user.
- **View Class:** `FavoriteList`
- **Usage:** Send a GET request to retrieve the list of favorite profiles.

### 10. Favorite Profile Detail

- **Endpoint:** `/api/favorite-detail/<int:pk>`
- **Method:** GET, PUT, DELETE
- **Description:** Retrieve, update, or delete details of a specific favorite profile.
- **View Class:** `FavoriteDetail`
- **Usage:** Send GET, PUT, or DELETE request with profile ID (`pk`) to perform respective operations.

### 11. List Messages

- **Endpoint:** `/api/message/list`
- **Method:** GET
- **Description:** Retrieve a list of messages exchanged by the authenticated user.
- **View Class:** `MessageListView`
- **Usage:** Send a GET request to retrieve the list of messages.

### 12. Delete Account

- **Endpoint:** `/api/account/delete`
- **Method:** POST
- **Description:** Delete authenticated user's account after confirming password.
- **View Class:** `DeleteAccountView`
- **Usage:** Send a POST request with password confirmation to delete the account.

### 13. Search Profiles

- **Endpoint:** `/api/account/search`
- **Method:** POST
- **Description:** Search user profiles based on age, university name, program, and username.
- **Function:** `search`
- **Usage:** Send a POST request with search criteria to retrieve matching profiles.

## Getting Started

To get started with using these API endpoints, follow the installation and setup instructions in the main README of this repository.

