# Reserva de quadras: especificação e contrato

Fonte única para backend, frontend e revisão. Mudança de contrato é feita aqui antes do código.

## Problema

Quadras esportivas alugam horários de uma hora, das 8h às 22h. O cliente vê os horários de amanhã,
escolhe um livre e informa o nome. O horário fica preso por 10 minutos enquanto ele paga; passado o
prazo, volta a ficar livre. Um horário de uma quadra nunca pertence a duas reservas ativas.

O mesmo cliente pode reservar várias quadras, no mesmo horário ou em horários diferentes (caso do
organizador). O sistema **alerta, mas não bloqueia**.

## Regras de negócio

- **RN1** Horários de início: 8 a 21 (14 por quadra). A última reserva vai das 21h às 22h.
- **RN2** Só é possível reservar para **amanhã**, calculado em `America/Sao_Paulo`.
- **RN3** Reserva nasce `pending` e vence em 10 minutos, pelo relógio do banco.
- **RN4** Reserva ativa = `confirmed`, ou `pending` com `expires_at > now()`.
- **RN5** Só uma reserva ativa por quadra + dia + horário, garantida pelo banco.
- **RN6** Reserva vencida não pode ser confirmada.
- **RN7** Cliente com reserva ativa no mesmo dia precisa confirmar o alerta para fazer outra. Sem limite de quantidade.
- **RN8** O cliente é reconhecido pelo cookie anônimo `client_id`, nunca pelo nome.
- **RN9** Pagamento fica fora do escopo; a equipe confirma manualmente.

## Pilha

- `backend/`: Python 3.13, Flask, SQLAlchemy 2, Alembic, psycopg 3, Flask-JWT-Extended, argon2-cffi, gunicorn, pytest.
- `frontend/`: Next.js (App Router), TypeScript estrito, Vitest + Testing Library.
- Postgres 17 e Docker Compose. Serviços: `db`, `api` (8000), `web` (3000).

## Modelo de dados

- `courts`: `id` inteiro, `name` único. Carga inicial: "Quadra 1" e "Quadra 2".
- `reservations`: `id` UUID, `court_id`, `date`, `hour` (CHECK 8 a 21), `customer_name` (1 a 80),
  `client_id` UUID, `status` (`pending`, `confirmed`, `expired`, `cancelled`), `expires_at`, `created_at`.
  Índice único parcial em `(court_id, date, hour)` onde `status IN ('pending','confirmed')`.
- `users`: `id`, `email` único (minúsculo), `password_hash`, `role` (`admin`, `atendente`), `active`.

**Criação, em uma transação:** (1) valida; (2) marca como `expired` a `pending` vencida daquele
horário; (3) se o horário estiver ocupado, `slot_taken`; (4) se o cliente tiver reserva ativa no dia
e não enviou `confirm_multiple`, `multiple_confirmation_required`; (5) insere. Violação do índice
único também vira `slot_taken`. **Confirmação:** UPDATE atômico condicionado a `pending` e não vencida.

## Contrato HTTP

O navegador chama `/api/*` no Next.js, que repassa para a API sem o prefixo `/api`, preservando cookies.
Datas `YYYY-MM-DD`; instantes ISO 8601 em UTC. Todo erro segue:

```json
{ "error": { "code": "slot_taken", "message": "Texto em português", "details": {} } }
```

JSON malformado: 400 `invalid_json`. Corpo que não é objeto: 422 `validation_error`.

### `GET /health` → 200 `{ "status": "ok" }`

### `GET /slots` (público)

Define o cookie `client_id` se não existir ou for inválido (UUID aleatório, HttpOnly, SameSite=Lax,
Secure por configuração `COOKIE_SECURE`).

```json
{
  "date": "2030-01-02",
  "courts": [
    { "id": 1, "name": "Quadra 1", "slots": [ { "hour": 8, "available": true } ] }
  ]
}
```

Nunca expõe nomes, situação ou dono da reserva.

### `POST /reservations` (público)

Entrada: `{ "court_id": 1, "date": "2030-01-02", "hour": 19, "customer_name": "Ana", "confirm_multiple": false }`

`confirm_multiple` é opcional. Nome é aparado nas pontas. Sem cookie válido, a API cria um.

Sucesso, 201, objeto **Reservation**:

```json
{ "id": "uuid", "court_id": 1, "court_name": "Quadra 1", "date": "2030-01-02", "hour": 19,
  "customer_name": "Ana", "status": "pending", "expires_at": "2030-01-01T15:10:00Z",
  "server_time": "2030-01-01T15:00:00Z" }
```

| HTTP | code | Quando | details |
|---|---|---|---|
| 422 | `validation_error` | Campo ausente, tipo errado, fora da grade, outro dia ou quadra inexistente | `{ "fields": { "customer_name": "mensagem" } }` |
| 409 | `slot_taken` | Horário ocupado | `{}` |
| 409 | `multiple_confirmation_required` | Cliente já tem reserva ativa no dia | `{ "same_hour": true, "reservations": [ { "court_name": "Quadra 1", "hour": 19 } ] }` |

O alerta não grava nada nem prende o horário.

### `GET /my-reservations` (cookie)

200 `{ "reservations": [Reservation] }`: só as ativas daquele cliente, para amanhã. Permite recuperar a contagem ao recarregar.

### Equipe (`Authorization: Bearer <jwt>`)

| Rota | Papéis | Resposta |
|---|---|---|
| `POST /auth/login` `{email, password}` | público | 200 `{ "access_token": "...", "user": { "id": 1, "email": "...", "role": "admin" } }`; 401 `invalid_credentials` igual para e-mail inexistente, senha errada ou inativo |
| `GET /auth/me` | ambos | 200 `{ "user": {...} }` |
| `GET /reservations?date=` | ambos | 200 `{ "reservations": [Reservation] }`; padrão amanhã; `pending` vencida aparece como `expired` |
| `POST /reservations/:id/confirm` | ambos | 200 Reservation; 404 `not_found`; 409 `reservation_not_confirmable` |
| `DELETE /reservations/:id` | admin | 200 Reservation `cancelled`; 404; 409 `reservation_not_cancellable` se já inativa |
| `GET /users` | admin | 200 `{ "users": [ { "id", "email", "role", "active" } ] }` |
| `POST /users` `{email, password, role}` | admin | 201 user; 422; 409 `email_taken`. Senha com 8 ou mais caracteres |
| `PATCH /users/:id` `{role?, active?}` | admin | 200 user; 404; 422; 409 `last_admin` ao remover o último admin ativo |

Token ausente, inválido, expirado ou de usuário inativo: 401 `unauthorized`. Papel sem permissão: 403
`forbidden`. O papel é lido do banco a cada requisição, não do token. Permissões ficam em um único
mapa papel → permissões. Token dura 60 minutos.

## Tela

- `/`: data de amanhã, grade por quadra com 14 horários, livres e ocupados distinguíveis sem depender só de cor.
  Escolher um livre pede o nome. Após reservar, mostra as reservas ativas do cliente com contagem regressiva,
  corrigida por `server_time`. Ao zerar, atualiza a grade.
- `multiple_confirmation_required`: diálogo que cita as reservas existentes e a nova, com destaque quando
  `same_hour`. Botões "Reservar também" (reenvia com `confirm_multiple: true`) e "Cancelar".
- `slot_taken`: avisa e atualiza a grade. Há estados de carregamento, erro e nova tentativa.
- `/equipe`: login, reservas, confirmar pagamento; cancelar e gerir usuários só para admin.
- Responsiva, utilizável por teclado, textos em português do Brasil.

## Critérios de aceite

- **CA1** A tela mostra os 14 horários de amanhã por quadra, livres ou ocupados.
- **CA2** Reservar com nome prende o horário por 10 minutos; sem nome, 422.
- **CA3** Em pedidos simultâneos para a mesma quadra e horário, só um vence (teste com conexões reais e paralelas).
- **CA4** Vencidos os 10 minutos, o horário fica livre e a reserva não pode ser confirmada.
- **CA5** Horário fora da grade ou outro dia é recusado, inclusive na virada do dia em São Paulo.
- **CA6** Sem token, 401; papel sem permissão, 403.
- **CA7** O projeto sobe do zero seguindo só o README.
- **CA8** Com reserva ativa no dia, nova tentativa alerta e não grava nada antes da confirmação.
- **CA9** Após confirmar, o cliente fica com as duas reservas, inclusive no mesmo horário.
- **CA10** Reserva vencida ou cancelada não gera alerta.
- **CA11** O alerta nunca mostra reservas de outro cliente.

## Decisões e limites

- A API usa Python com Flask, em vez do Ruby pedido no enunciado.
- Várias quadras, login da equipe e papéis ampliam o enunciado, que cita uma quadra e deixa login de fora.
- Sem login do cliente, o alerta vale por navegador; em outro aparelho ele não aparece.
- Sem limite de requisições: um cliente mal-intencionado pode prender muitos horários por 10 minutos.
