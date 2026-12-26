"""
Django settings for core project.
"""

import os
from pathlib import Path
from datetime import timedelta
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables
load_dotenv()

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-change-this-in-production')

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'

# I828: JWT の署名鍵も同じ値なので、公開されている値で本番を動かすと誰でもログインの印を作れる。
# システムチェックは gunicorn・celery の起動では動かないので、設定の読み込みで止める（値は出さない）
SECRET_KEY_MIN_LENGTH = 50  # Django の security.W009 と同じ基準
if not DEBUG and (len(SECRET_KEY) < SECRET_KEY_MIN_LENGTH or SECRET_KEY.startswith('django-insecure-')):
    raise ImproperlyConfigured(
        f'DEBUG=False では、{SECRET_KEY_MIN_LENGTH} 文字以上の乱数の SECRET_KEY を環境変数で設定してください')

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')

# Application definition
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    # refresh トークンの失効の表（I620 で #501 から同梱。登録用リンクの発行でログイン中の状態を切る）
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'django_filters',
    'drf_spectacular',
]

LOCAL_APPS = [
    'accounts',
    'problems',
    'studylogs',
    'dashboard',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'core.middleware.SecurityHeadersMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'core.middleware.RequestLoggingMiddleware',  # リクエストログ出力
    'core.enhanced_logging.ErrorContextMiddleware',  # エラー詳細情報収集
    'core.middleware.MonitoringMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'django_ratelimit.middleware.RatelimitMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'

# Database
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.getenv('DB_NAME', 'learning_app'),
        'USER': os.getenv('DB_USER', 'postgres'),
        'PASSWORD': os.getenv('DB_PASSWORD', 'password'),
        'HOST': os.getenv('DB_HOST', 'localhost'),
        'PORT': os.getenv('DB_PORT', '5432'),
    }
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {
            'min_length': 8,
        }
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'ja'
TIME_ZONE = 'Asia/Tokyo'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# 画像の中身は DB に保存する（I587）。MEDIA_URL・MEDIA_ROOT は使わない

# Frontend URL
FRONTEND_URL = os.getenv('FRONTEND_URL', 'http://localhost:3000')

# パスキー（WebAuthn・I619）。RP ID を後で変えると登録済みのパスキーが全部使えなくなる
WEBAUTHN_RP_ID = os.getenv('WEBAUTHN_RP_ID', 'localhost')
WEBAUTHN_RP_NAME = os.getenv('WEBAUTHN_RP_NAME', '学習アプリ')
WEBAUTHN_ALLOWED_ORIGINS = [
    origin.strip() for origin in os.getenv('WEBAUTHN_ALLOWED_ORIGINS', FRONTEND_URL).split(',') if origin.strip()
]
WEBAUTHN_CHALLENGE_TTL_SECONDS = 300  # challenge の期限。options の timeout も同じ値（ミリ秒）にする
PASSKEY_REAUTH_MAX_AGE_SECONDS = 300  # 本人確認の有効時間（設計確認メモ: 5 分）
PASSKEY_MAX_PER_USER = 20  # 1 人のパスキーの上限（一覧の 1 ページ＝20 件に収める）
REGISTRATION_LINK_TTL_SECONDS = 3600  # 登録用リンクの期限（I620 の設計確認メモ: 1 時間）
REGISTRATION_LINK_PATH = '/passkey-setup'  # 登録用リンクで開く画面の道筋（値は # の後ろに付ける）
# 登録用リンクの土台。パスキーは origin が一致しないと登録できないので、既定はパスキーを許す最初の画面の origin
# 一覧が空でも読み込みで落とさない（空の一覧は accounts.checks の E001 が報告する・I620 F3）
REGISTRATION_LINK_BASE_URL = os.getenv('REGISTRATION_LINK_BASE_URL', (WEBAUTHN_ALLOWED_ORIGINS or [FRONTEND_URL])[0])

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom user model
AUTH_USER_MODEL = 'accounts.User'

# Django REST Framework
# スロットル設定（DEFAULT_THROTTLE_CLASSES/RATES・NUM_PROXIES）は下方の Rate Limiting セクション参照（I127）
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': [],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'EXCEPTION_HANDLER': 'core.exceptions.custom_exception_handler',
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
        'rest_framework.parsers.MultiPartParser',
    ],
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# API の契約（OpenAPI のスキーマ）の作り方（I493）。スキーマを見せる URL は作らない
# 契約に入れるパスは core/openapi.py の CONTRACT_PATHS。作り直し方は docs/runbooks/common-commands.md
SPECTACULAR_SETTINGS = {
    'TITLE': 'study-app API',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'PREPROCESSING_HOOKS': ['core.openapi.only_contract_paths'],
    'ENUM_NAME_OVERRIDES': {
        'DashboardRecommendationKindEnum': 'dashboard.serializers.RECOMMENDATION_KIND_CHOICES',
        'DashboardAnalyticsGranularityEnum': 'dashboard.serializers.GRANULARITY_CHOICES',
        # /signup の organization_type と組織の情報の type が同じ選択肢（I678）
        'OrganizationTypeEnum': 'accounts.serializers.ORGANIZATION_TYPE_CHOICES',
    },
}

# JWT Configuration
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'ALGORITHM': 'HS256',
    'SIGNING_KEY': SECRET_KEY,
    'VERIFYING_KEY': None,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
}

# CORS Configuration
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

CORS_ALLOW_CREDENTIALS = True

# カスタムヘッダーを許可
# Authentication Backends
AUTHENTICATION_BACKENDS = [
    'accounts.backends.EmailOrUserIdBackend',  # Custom backend for email or user_id login
    'django.contrib.auth.backends.ModelBackend',  # Default Django backend
]

CORS_ALLOW_HEADERS = [
    'accept',
    'accept-encoding',
    'authorization',
    'cache-control',  # フロントエンドのキャッシュ制御用
    'content-type',
    'dnt',
    'origin',
    'user-agent',
    'x-csrftoken',
    'x-requested-with',
    'x-user-actions',  # カスタムヘッダーを追加
    'idempotency-key',  # クイズ開始の重複送信防止（I158）
    'x-reauth-token',  # パスキーの登録・削除の前の本人確認の印（I619）
]

# Redis Configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
# I698・I703: Redis が接続したまま返事をしないとき、どの接続も永遠に待たないよう付ける上限（秒）。
# ブローカー・Celery の結果の保存先・キャッシュの全部で同じ値を使う（規約 §14）
REDIS_SOCKET_TIMEOUT_SECONDS = 5

# Celery Configuration
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
# I698: ブローカー（送る側・ワーカー・テスト）の上限
# （kombu の Redis の転送は既定で上限なし。ワーカーの BRPOP の待ち〔1 秒〕より長くする）
CELERY_BROKER_TRANSPORT_OPTIONS = {
    'socket_timeout': REDIS_SOCKET_TIMEOUT_SECONDS,
    'socket_connect_timeout': REDIS_SOCKET_TIMEOUT_SECONDS,
}
# I703: 結果の保存先の上限（celery の既定は読み書き 120 秒・接続は上限なし）
CELERY_REDIS_SOCKET_TIMEOUT = REDIS_SOCKET_TIMEOUT_SECONDS
CELERY_REDIS_SOCKET_CONNECT_TIMEOUT = REDIS_SOCKET_TIMEOUT_SECONDS

# Cache Configuration
# I703: どのキャッシュも上限（REDIS_CACHE_SOCKET_TIMEOUT_SECONDS）で失敗に変える（部品の既定に頼らない）。
# キャッシュは 1 回の要求で何度も呼ぶ（問題の一覧・監視の記録・スロットリングで 8〜10 回）ので、
# 1 回で済むブローカー・結果の保存先（5 秒）より短くし、障害の間も画面の通信の打ち切り（10 秒）の中で返す。
# ふだんの Redis は同じネットワークの中で数ミリ秒で返る
REDIS_CACHE_SOCKET_TIMEOUT_SECONDS = 0.5
# default・problems・analytics は失敗を無視してキャッシュ無しで続ける（IGNORE_EXCEPTIONS）。
# sessions（管理画面のログイン）は無視しない: 無視すると、ログインしたのにすぐ外れる分かりにくい壊れ方になる
_REDIS_CACHE_TIMEOUT_OPTIONS = {
    'SOCKET_TIMEOUT': REDIS_CACHE_SOCKET_TIMEOUT_SECONDS,
    'SOCKET_CONNECT_TIMEOUT': REDIS_CACHE_SOCKET_TIMEOUT_SECONDS,
}
# I703: 無視した失敗を django-redis のロガーに例外として残す（握りつぶさない・規約 §14）
DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            **_REDIS_CACHE_TIMEOUT_OPTIONS,
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'CONNECTION_POOL_KWARGS': {
                'max_connections': 50,
                'retry_on_timeout': True,
            },
            'COMPRESSOR': 'django_redis.compressors.zlib.ZlibCompressor',
            'IGNORE_EXCEPTIONS': True,
        },
        'KEY_PREFIX': 'learning_app',
        'VERSION': 1,
        'TIMEOUT': 300,  # 5分のデフォルトタイムアウト
    },
    'sessions': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            **_REDIS_CACHE_TIMEOUT_OPTIONS,
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'KEY_PREFIX': 'learning_app_sessions',
        'TIMEOUT': 1800,  # 30分
    },
    'problems': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            **_REDIS_CACHE_TIMEOUT_OPTIONS,
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'IGNORE_EXCEPTIONS': True,
        },
        'KEY_PREFIX': 'learning_app_problems',
        'TIMEOUT': 3600,  # 1時間
    },
    'analytics': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            **_REDIS_CACHE_TIMEOUT_OPTIONS,
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
            'IGNORE_EXCEPTIONS': True,
        },
        'KEY_PREFIX': 'learning_app_analytics',
        'TIMEOUT': 1800,  # 30分
    }
}

# Email Configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.sendgrid.net')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', 'apikey')
EMAIL_HOST_PASSWORD = os.getenv('SENDGRID_API_KEY', '')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@learningapp.com')

# Security Settings
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

if not DEBUG:
    SECURE_SSL_REDIRECT = True
    # https は nginx が受けて http で中継する（I828）。信じてよいのは、nginx がこのヘッダーを必ず上書きし
    # （frontend/nginx-proxy.conf）、backend のポートを外に開かない（docker-compose.prod.yml）ときだけ
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    # includeSubDomains・preload は付けない: 同じドメインのほかの名前まで縛り、取り消しに時間がかかる
    SECURE_HSTS_SECONDS = 31536000

# Rate Limiting
# デフォルト True（本番・開発環境）。E2E CI では RATELIMIT_ENABLE=false を設定して無効化する（12-Factor App）。
# このスイッチは django-ratelimit（accounts の認証系）と DRF スロットル（API 全体・I127）の両方に効く。
RATELIMIT_ENABLE = os.environ.get('RATELIMIT_ENABLE', 'True').lower() != 'false'
RATELIMIT_USE_CACHE = 'default'

# DRF スロットル（I127: API 全体の基本レート制限。使用キャッシュは default=Redis・
# IGNORE_EXCEPTIONS=True のため Redis 断時はフェイルオープン=可用性優先）
# クラスリストは無条件の定数とし、有効スイッチ・レート値は core/throttling.py の
# アプリ専用クラスがリクエスト時にライブ評価する（import 時スナップショット回避・計画 発見4）。
API_THROTTLE_ENABLED = RATELIMIT_ENABLE  # DRF スロットル有効スイッチ（リクエスト時にライブ参照される）
REST_FRAMEWORK['DEFAULT_THROTTLE_CLASSES'] = [
    'core.throttling.AppAnonRateThrottle',
    'core.throttling.AppUserRateThrottle',
]
REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {
    'anon': '60/min',   # 未認証: IP ごと（登録画面の科目取得等は数 req/min で余裕）
    'user': '300/min',  # 認証済み: ユーザーごと（1 問/秒のクイズ回答=60 req/min でも 300/min に余裕で抵触しない）
    # パスキー（I619）。DRF のレートは単位が 1 つ（1 分）しか書けない。options と検証は別の scope
    # にし、学校・会社の NAT（同じ IP）でも 1 分に 10 回のログインを通す
    'passkey_login_options': '20/min',
    'passkey_login': '10/min',
    'passkey_reauth': '5/min',
    # 登録用リンク（I620）。ログインと同じ考え方で、認証なしで challenge の行を増やされないようにする
    'registration_link_options': '20/min',
    'registration_link': '10/min',
    # /signup（I666）。登録用リンクと同じ考え方で、認証なしで challenge の行・利用者を増やされないようにする
    'signup_options': '20/min',
    'signup': '10/min',
}
# 本番は nginx 1 段（X-Forwarded-For を上書き・frontend/nginx-proxy.conf）。XFF が無い直アクセスは
# REMOTE_ADDR に自動フォールバックするため開発環境でもこの値のままでよい。
REST_FRAMEWORK['NUM_PROXIES'] = 1

# Logging
# 拡張ログ設定をインポート
from .enhanced_logging import ENHANCED_LOGGING_CONFIG  # noqa: E402

# ログ設定を拡張版に置き換え
LOGGING = ENHANCED_LOGGING_CONFIG

# OpenAI API Configuration
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')

# Session Configuration
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'sessions'
SESSION_COOKIE_AGE = 1800  # 30分
SESSION_SAVE_EVERY_REQUEST = True

# Application specific settings
STUDY_SESSION_TIMEOUT_MINUTES = 30
MAX_QUIZ_QUESTIONS_PER_SESSION = 50
SPACED_REPETITION_INTERVALS = [1, 3, 7, 14, 30, 90]  # days

# Cache settings
CACHE_MIDDLEWARE_SECONDS = 300
CACHE_MIDDLEWARE_KEY_PREFIX = 'learning_app'

# Cache timeouts for different data types
CACHE_TIMEOUTS = {
    'user_profile': 1800,        # 30分
    'problem_list': 3600,        # 1時間
    'subject_list': 7200,        # 2時間
    'analytics_daily': 1800,     # 30分
    'analytics_weekly': 3600,    # 1時間
    'spaced_repetition': 300,    # 5分
}
