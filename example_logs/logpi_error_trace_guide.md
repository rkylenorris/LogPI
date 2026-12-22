# LogPI Sample Dataset — Error Trace Guide

This guide documents two multi-service cascading failures embedded across four heterogeneous log formats generated for **LogPI** testing and portfolio demonstrations.

## Included Log Files

| File | Format | Timezone in Raw File | Parser Strategy |
| :--- | :--- | :--- | :--- |
| `nginx_access.log` | Nginx Combined Access Log | `-0500` (EST) | Regex |
| `syslog_system.log` | RFC 3164 Syslog (no year) | Local EST (`09:xx`) | Tokenizer + year inference (`2026`) |
| `app_events.jsonl` | JSON Lines (`.jsonl`) | UTC (`Z`) | JSON parser |
| `worker_logfmt.log` | `logfmt` (`key=value`) | UTC (`Z`) | `logfmt` tokenizer |

> **Timezone Normalization Check:** `nginx_access.log` and `syslog_system.log` emit local EST timestamps (`09:05:xx -0500`), while `app_events.jsonl` and `worker_logfmt.log` emit UTC (`14:05:xxZ`). LogPI must normalize all timestamps to UTC before chronological sorting.

---

## Incident 1: Checkout Payment Timeout & PostgreSQL Connection Pool Exhaustion

* **Trace ID:** `tr-8f3a9c21-4e7b-41d0-9b2a-11c4f0a8e210`
* **Client IP:** `198.51.100.42`
* **UTC Window:** `2026-12-21T14:05:10Z` – `2026-12-21T14:05:45Z`
* **Root Cause:** PostgreSQL exhausted its available connection slots (`92/100` → `FATAL: remaining connection slots are reserved`), causing `payment-service` to fail DB acquisition, `api-gateway` / Nginx to return `504 Gateway Timeout`, and `order-worker` to abort after 3 retries.

### Chronological Event Chain (Normalized UTC)

1. **14:05:10Z** — `nginx_access.log` (`09:05:10 -0500`) & `app_events.jsonl`: Client `198.51.100.42` starts checkout for `cart-7741` (`$149.99`).
2. **14:05:12Z** — `app_events.jsonl`: `payment-service` attempts to acquire a connection from `primary_pg`.
3. **14:05:13Z** — `worker_logfmt.log`: `order-worker` starts inventory reservation (`job-5021`).
4. **14:05:18Z** — `syslog_system.log` (`Dec 21 09:05:18`): PostgreSQL warns connection pool is at `92%`.
5. **14:05:25Z** — `syslog_system.log` (`Dec 21 09:05:25`): PostgreSQL logs `FATAL: remaining connection slots are reserved`.
6. **14:05:26Z** — `app_events.jsonl`: `payment-service` throws `db_pool_exhausted` (`wait_ms: 13886`).
7. **14:05:27Z** — `worker_logfmt.log`: `order-worker` delays DB commit (`retry_count=1`).
8. **14:05:31Z** — `syslog_system.log` (`Dec 21 09:05:31`): Nginx logs upstream timeout for `POST /api/v1/checkout`.
9. **14:05:42Z** — `nginx_access.log` (`09:05:42 -0500`) & `app_events.jsonl`: `504` returned to `198.51.100.42` (`duration_ms: 31688`).
10. **14:05:44Z–14:05:45Z** — `worker_logfmt.log` & `syslog_system.log`: `order-worker` aborts (`retry_count=3`), PostgreSQL resets peer connection.

---

## Incident 2: Brute-Force Login Burst & Redis OOM Crash

* **Trace ID:** `tr-2c7d4e10-9a3f-48b2-a119-77e8d0b3f904`
* **Client IP:** `203.0.113.87`
* **UTC Window:** `2026-12-21T14:12:02Z` – `2026-12-21T14:12:40Z`
* **Root Cause:** Repeated failed auth probes from `203.0.113.87` coincided with memory pressure on `prod-cache-01`, triggering the Linux OOM killer against `redis-server`. Both `auth-service` (`500 Internal Server Error`) and `security-audit` worker subsequently failed with `ECONNREFUSED`.

### Chronological Event Chain (Normalized UTC)

1. **14:12:02Z–14:12:06Z** — `nginx_access.log` (`09:12:02–09:12:06 -0500`): Three `401` responses to `POST /api/v1/auth/login` from `203.0.113.87` (`curl/8.9.1`).
2. **14:12:03Z–14:12:07Z** — `syslog_system.log`: `sshd` records invalid user `admin` probes and failed password from `203.0.113.87`.
3. **14:12:06.842Z** — `app_events.jsonl`: `auth-service` flags `auth_rate_limit_exceeded` (`attempt: 3`).
4. **14:12:08Z** — `worker_logfmt.log`: `security-audit` enqueues a 3600s IP block rule for `203.0.113.87`.
5. **14:12:19Z–14:12:28Z** — `syslog_system.log`: `redis-server` fails background save (`Cannot allocate memory`) and drops stale rate-limit buckets.
6. **14:12:34Z** — `syslog_system.log`: Kernel OOM-killer terminates `redis-server` (PID `1042`).
7. **14:12:35Z** — `nginx_access.log` & `app_events.jsonl`: Next login request returns `500` with `redis_connection_refused`.
8. **14:12:38Z–14:12:40Z** — `worker_logfmt.log` & `syslog_system.log`: `security-audit` fails to persist block rule (`ECONNREFUSED`), and `systemd` logs `redis-server.service` killed with signal 9.
