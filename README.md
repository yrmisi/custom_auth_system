# Custom Authentication & RBAC System

A Django REST Framework-based custom authentication and role-based access control (RBAC) system. This application implements its own authentication mechanism (UUID token-based) and a database-driven permission model — **not** relying on Django's built-in auth framework for API access.

---

## Architecture Overview

### Authentication Scheme

The system uses **UUID token-based authentication**:

1. On **login**, the server generates a unique UUID token stored in the `UserToken` table.
2. The client includes this token in every subsequent request via the `Authorization: Token <uuid>` header.
3. On **logout**, the token is deleted from the database (the user account remains active).
4. On **soft-delete**, the user's `is_active` flag is set to `False` and all their tokens are purged. The account remains in the database but cannot authenticate.

### Authorization Scheme (RBAC)

Access control follows a **Role-Based Access Control** model driven entirely by database records:

```
User ──(M2M)──> Role ──(M2M)──> AccessRule ──(FK)──> Action
                                     └──(FK)──> Resource
```

**Database tables:**
****
| Table | Description |
|---|---|
| **`access_action`** | Atomic actions: `read`, `create`, `update`, `delete`, `execute` |
| **`access_resource`** | Protected resources: `vpn_configs`, `access_control`, `admin_panel`, etc. |
| **`access_accessrule`** | A unique pair of `(resource, action)` — e.g. "can read vpn_configs" |
| **`access_role`** | Named group of access rules: `admin`, `operator`, `customer` |
| **`users_user_roles`** | M2M linking users to roles |

**Permission check flow:**

1. A view declares `resource_name = "some_resource"`.
2. The HTTP method is mapped to an action (`GET → read`, `POST → create`, etc.).
3. `RBACResourcePermission` queries: *does this user have any role with an AccessRule matching this resource + action?*
4. If **yes** → 200. If **no token** → 401. If **token but no permission** → 403.

### Seeded Roles (out of the box)

| Role | Permissions |
|---|---|
| **admin** | Full (`read`, `create`, `update`, `delete`, `execute`) on **all** resources |
| **operator** | `read`, `execute` on `vpn_configs`, `server_stats`; `read` on `access_control` |
| **customer** | `read` only on `vpn_configs` |

---

## Database Schema

```
┌──────────────────────┐     ┌──────────────────────┐
│       users_user     │     │     access_role      │
├──────────────────────┤     ├──────────────────────┤
│ id (PK)              │     │ id (PK)              │
│ email (unique)       │     │ name (unique)        │
│ first_name           │     └──────────┬───────────┘
│ last_name            │                │
│ middle_name          │                │ M2M
│ is_active            │                │
│ password (hashed)    │     ┌──────────▼───────────┐
│ last_login           │     │  users_user_roles    │
└──────────┬───────────┘     ├──────────────────────┤
           │ M2M             │ user_id (FK → user)  │
           │                 │ role_id (FK → role)  │
           │                 └──────────────────────┘
           │
           │                 ┌──────────────────────┐
           │                 │   access_accessrule  │
           │     ┌───────────┤──────────────────────┤
           │     │           │ id (PK)              │
           ▼     ▼           │ resource_id (FK)     │
┌──────────────────────┐     │ action_id (FK)       │
│    users_usertoken    │     │ UNIQUE(resource,action)│
├──────────────────────┤     └──────────┬───────────┘
│ id (PK)              │                │
│ key (UUID, unique)   │                │ M2M
│ user_id (FK)         │                │
│ created_at           │     ┌──────────▼───────────┐
└──────────────────────┘     │ access_role_access_rules │
                             ├──────────────────────┐
┌──────────────────────┐     │ role_id (FK)         │
│    access_action     │     │ accessrule_id (FK)   │
├──────────────────────┤     └──────────────────────┘
│ id (PK)              │
│ name (unique)        │     ┌──────────────────────┐
└──────────┬───────────┘     │   access_resource    │
           │                 ├──────────────────────┤
           │                 │ id (PK)              │
           ▼                 │ name (unique)        │
┌──────────────────────┐     │ description          │
│   access_resource    │     └──────────────────────┘
├──────────────────────┤
│ id (PK)              │
│ name (unique)        │
│ description          │
└──────────────────────┘
```

---

## API Endpoints

### Public (no authentication required)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/register/` | Register a new user |
| `POST` | `/api/login/` | Login with email + password, returns token |

### Authenticated (valid token required)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/logout/` | Invalidate current token |
| `GET`  | `/api/profile/` | Get current user profile |
| `PATCH`| `/api/profile/` | Update profile fields |
| `DELETE`| `/api/profile/` | Soft-delete account |

### RBAC-protected resources

| Method | Path | Resource | Action |
|--------|------|----------|--------|
| `GET` | `/api/services/vpn/` | `vpn_configs` | `read` |
| `POST` | `/api/services/vpn/` | `vpn_configs` | `create` |

### Admin-only (requires `admin_panel` access)

| Method | Path | Resource | Action |
|--------|------|----------|--------|
| `PATCH` | `/api/admin/roles/<role_id>/` | `admin_panel` | `update` |

### Access Control (requires `access_control` access)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/access/dashboard/` | List all roles and their rules |
| `GET` | `/api/access/resources/` | List all resources |
| `POST` | `/api/access/resources/` | Create a new resource |
| `POST` | `/api/access/roles/<role_id>/rules/` | Add rules to a role |
| `DELETE` | `/api/access/roles/<role_id>/rules/` | Remove a rule from a role |

### API Documentation

Once the server is running:

- Swagger UI: `http://localhost:8000/api/docs/`
- ReDoc: `http://localhost:8000/api/redoc/`
- OpenAPI schema: `http://localhost:8000/api/schema/`

---

## Quick Start

### Prerequisites

- Python 3.14+
- [uv](https://github.com/astral-sh/uv) package manager

### Setup

```bash
# Install dependencies
uv sync

# Navigate to Django project
cd auth_system

# Apply migrations (creates tables + seed data)
uv run python manage.py migrate

# Create a superuser
uv run python manage.py createsuperuser

# Run the development server
uv run python manage.py runserver
```

### Example Usage

```bash
# 1. Register
curl -X POST http://localhost:8000/api/register/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","first_name":"John","last_name":"Doe","password":"secret123","password_confirm":"secret123"}'

# 2. Login
curl -X POST http://localhost:8000/api/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","password":"secret123"}'
# Response: {"token": "uuid-here", "email": "user@test.com"}

# 3. Access protected resource (replace TOKEN)
curl -H "Authorization: Token TOKEN" http://localhost:8000/api/services/vpn/

# 4. Get profile
curl -H "Authorization: Token TOKEN" http://localhost:8000/api/profile/

# 5. Logout
curl -X POST -H "Authorization: Token TOKEN" http://localhost:8000/api/logout/
```

---

## Project Structure

```
auth_system/
├── manage.py
├── auth_system/          # Django project settings
│   ├── settings.py
│   ├── urls.py
│   └── ...
├── core/                 # Shared utilities
│   ├── authentication.py # CustomTokenAuthentication
│   ├── permissions.py    # RBACResourcePermission
│   └── middleware.py     # AuthAuditMiddleware
├── users/                # User management app
│   ├── models.py         # User, UserToken
│   ├── views.py          # Register, Login, Profile, etc.
│   ├── serializers.py
│   ├── urls.py
│   └── admin.py
├── access/               # RBAC app
│   ├── models.py         # Action, Resource, AccessRule, Role
│   ├── views.py          # Dashboard, Role management
│   ├── serializers.py
│   ├── urls.py
│   ├── admin.py
│   └── migrations/
│       ├── 0001_initial.py
│       └── 0002_seed_initial_data.py  # Seeds roles & rules
└── logs/
    └── auth_events.log   # Audit log for 401/403 events
```

---

## Technology Stack

- **Django 6.0** — Web framework
- **Django REST Framework 3.17** — API layer
- **SQLite** — Default database (use Postgres in production)
- **drf-spectacular** — OpenAPI/Swagger documentation
- **django-filter** — Query filtering

---

## Production Notes

For production deployment:

1. **Replace `SECRET_KEY`** with a secure, environment-variable-based key.
2. **Set `ALLOWED_HOSTS`** to your domain(s).
3. **Use PostgreSQL** instead of SQLite:

   ```python
   DATABASES = {
       "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": settings.db.name,
        "USER": settings.db.user,
        "PASSWORD": settings.db.password.get_secret_value(),
        "HOST": settings.db.host,
        "PORT": settings.db.port,
        "OPTIONS": {
            "pool": settings.db.pool,
        },
    }
   }
   ```

4. **Set `DEBUG = False`**.
5. **Add HTTPS** and configure CSRF accordingly.
6. Consider adding token expiration/rotation for enhanced security.
