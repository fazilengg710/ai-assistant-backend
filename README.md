# 🤖 AI Personal Assistant — FastAPI Microservice

Production-ready FastAPI backend for the AI Personal Assistant platform.  
**12 PostgreSQL tables · JWT Auth · Stripe · OpenAI · Redis · Celery · Docker**

---

## 📁 Project Structure

```
ai-assistant-api/
├── app/
│   ├── main.py                    # FastAPI app, middleware, routers
│   ├── api/v1/endpoints/
│   │   ├── auth.py                # Register, login, OTP, 2FA, password reset
│   │   ├── users.py               # Profile, tasks, conversations, memory, notifications
│   │   ├── billing.py             # Subscriptions (Stripe), payments, integrations
│   │   ├── admin.py               # Admin dashboard, analytics, user management
│   │   └── ai_chat.py             # AI conversation endpoint (OpenAI)
│   ├── core/
│   │   ├── config.py              # Pydantic settings from .env
│   │   ├── security.py            # JWT, bcrypt, OTP, TOTP
│   │   └── dependencies.py        # Auth guards (user / admin / premium)
│   ├── db/database.py             # Async SQLAlchemy engine + session
│   ├── models/models.py           # All 12 ORM models
│   ├── schemas/schemas.py         # All Pydantic request/response schemas
│   ├── services/
│   │   ├── ai_service.py          # OpenAI GPT-4o intent + entity extraction
│   │   ├── email_service.py       # SMTP email (verification, reset)
│   │   └── redis_service.py       # OTP caching, rate-limit counters
│   └── workers/
│       ├── celery_app.py          # Celery + beat schedule
│       └── tasks.py               # Background: notifications, sub expiry, session cleanup
├── migrations/
│   ├── env.py                     # Alembic async env
│   └── versions/001_initial.py    # Initial migration (all 12 tables)
├── scripts/init.sql               # Pure SQL: DROP + CREATE all tables + seed admin
├── tests/test_api.py              # pytest-asyncio integration tests
├── nginx/nginx.conf               # Reverse proxy + rate limiting
├── docker-compose.yml             # Full local stack
├── Dockerfile                     # Multi-stage production image
├── alembic.ini
├── requirements.txt
└── .env.example
```

---

## 🗄️ Database Tables (12 Tables)

| # | Table | Description |
|---|-------|-------------|
| 1 | `users` | Auth, roles, OAuth, 2FA, lockout |
| 2 | `sessions` | JWT session tracking per device |
| 3 | `conversations` | Multi-turn AI conversations |
| 4 | `integrations` | Outlook, Exchange, Jira, Trello tokens |
| 5 | `tasks` | AI-created tasks with external sync |
| 6 | `messages` | Conversation messages with intent/entities |
| 7 | `memory` | Semantic memory (premium, opt-in) |
| 8 | `notifications` | Smart reminders + delivery tracking |
| 9 | `subscriptions` | Monthly/annual plans via Stripe |
| 10 | `payments` | Payment history with Stripe reconciliation |
| 11 | `ai_feedback` | 1–5 star ratings per conversation |
| 12 | `audit_logs` | Immutable admin action log |

---

## 🚀 Quick Start

### 1. Clone & Configure
```bash
git clone <repo>
cd ai-assistant-api
cp .env.example .env
# Edit .env with your actual keys
```

### 2. Run with Docker Compose (recommended)
```bash
docker compose up --build
```
API available at: `http://localhost:8000`  
Docs (dev mode): `http://localhost:8000/api/docs`

### 3. Or run locally
```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Start Postgres and Redis first, then:
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 4. Fresh database from SQL (alternative to Alembic)
```bash
psql -U postgres -d ai_assistant -f scripts/init.sql
```

---

## 🔐 API Endpoints

### Authentication (`/api/v1/auth`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/register` | Sign up (email + password) |
| POST | `/verify-email` | Verify OTP from email |
| POST | `/login` | Login → JWT access + refresh tokens |
| POST | `/logout` | Invalidate session |
| POST | `/forgot-password` | Send reset OTP |
| POST | `/reset-password` | Reset with OTP |
| POST | `/refresh` | Refresh access token |

### Users & Tasks (`/api/v1`)
| Method | Path | Description |
|--------|------|-------------|
| GET | `/users/me` | Get own profile |
| PATCH | `/users/me` | Update profile |
| POST | `/tasks/` | Create task |
| GET | `/tasks/` | List tasks (filter by status/priority) |
| PATCH | `/tasks/{id}` | Update task |
| DELETE | `/tasks/{id}` | Delete task |

### AI Chat (`/api/v1/ai`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/ai/chat` | Send message → AI responds, creates tasks |
| POST | `/ai/execute-task/{id}` | Execute task via integration |

### Conversations (`/api/v1/conversations`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/conversations/` | Start conversation |
| GET | `/conversations/` | List conversations |
| GET | `/conversations/{id}/messages` | Get messages |
| POST | `/conversations/{id}/end` | End conversation |

### Subscriptions & Billing (`/api/v1`)
| Method | Path | Description |
|--------|------|-------------|
| POST | `/subscriptions/checkout` | Stripe checkout session |
| GET | `/subscriptions/me` | Get active subscription |
| POST | `/subscriptions/cancel` | Cancel subscription |
| POST | `/subscriptions/webhook/stripe` | Stripe webhook handler |
| GET | `/payments/` | Payment history |

### Admin (`/api/v1/admin`) — Admin only
| Method | Path | Description |
|--------|------|-------------|
| GET | `/admin/dashboard` | Dashboard stats |
| GET | `/admin/users` | List all users |
| PATCH | `/admin/users/{id}` | Update user role/status |
| DELETE | `/admin/users/{id}` | Delete user |
| GET | `/admin/audit-logs` | Full audit trail |
| GET | `/admin/analytics/conversations` | Conversation analytics |
| GET | `/admin/analytics/tasks` | Task analytics |

---

## 🔒 Security Features

- **JWT** access tokens (30 min users / 15 min admins) + refresh tokens (7 days)
- **Bcrypt** password hashing
- **Account lockout** after 5 failed attempts (15-min block)
- **OTP** email verification (5-min TTL via Redis)
- **TOTP 2FA** support (optional per user)
- **Password complexity** enforcement (8+ chars, upper, lower, digit, special)
- **Password expiry** (90 days for admins)
- **Rate limiting** via slowapi (60 req/min general, 10 req/min auth)
- **RBAC** (user / admin / premium guards)
- **Security headers** (HSTS, X-Frame-Options, CSP)
- **Session tracking** per device with ip_address

---

## 🧪 Running Tests

```bash
pytest tests/ -v --cov=app --cov-report=html
```

---

## 🌍 Environment Variables

See `.env.example` for all required variables.  
Key groups: Database, Security, Redis, Email, Stripe, OpenAI, Pinecone, OAuth.

---

## 📊 Monitoring

- **Prometheus metrics**: `GET /metrics`
- **Health check**: `GET /health`  
- **Structured JSON logs** via structlog (production mode)
- **Audit trail**: all admin actions logged to `audit_logs` table

---

## 🔧 Tech Stack

| Layer | Technology |
|-------|-----------|
| API Framework | FastAPI 0.111 |
| ORM | SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 |
| Migrations | Alembic |
| Cache / Queue | Redis 7 |
| Background Jobs | Celery + Celery Beat |
| AI | OpenAI GPT-4o |
| Vector Memory | Pinecone |
| Payments | Stripe |
| Auth | JWT (python-jose) + bcrypt |
| 2FA | PyOTP (TOTP) |
| Monitoring | Prometheus + structlog |
| Containerisation | Docker + Docker Compose |
| Proxy | Nginx |

---

## 🔑 Default Admin Credentials

After running `scripts/init.sql`:
- **Email**: `admin@aiassistant.com`
- **Password**: `Admin@12345`

> ⚠️ Change immediately after first login!
