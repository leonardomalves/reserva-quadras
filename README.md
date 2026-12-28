# Reserva de quadras

O cliente vê os horários de amanhã, escolhe um livre e informa o nome. O horário fica preso por 10
minutos enquanto ele paga; sem confirmação, volta a ficar livre. Um horário de uma quadra nunca tem
duas reservas ativas.

## Como rodar

Requisito: Docker com Docker Compose, em execução.

1. Crie o arquivo de ambiente:

   ```bash
   cp .env.example .env
   ```

2. Suba tudo (banco, API e tela). As migrações e os dados iniciais rodam sozinhos:

   ```bash
   docker compose up --build
   ```

3. Abra:
   - Cliente: <http://localhost:3000>
   - Equipe: <http://localhost:3000/equipe>
   - API: <http://localhost:8000/health>

Se as portas estiverem ocupadas, altere `WEB_PORT` e `API_PORT` no `.env`.

Usuários de desenvolvimento, definidos no `.env`:

| Papel | E-mail | Senha |
|---|---|---|
| admin | `admin@quadras.example` | `admin-dev-123` |
| atendente | `atendente@quadras.example` | `atendente-dev-123` |

Para apagar os dados e recomeçar: `docker compose down -v`.

## Testes

API, contra um Postgres real e descartável:

```bash
docker compose --profile test run --rm --build api-test
```

Tela (requer Node.js 22.20 ou superior da linha 22):

```bash
cd frontend
npm ci
npm test
```

## Como funciona

- **Reserva dupla:** um índice único parcial no Postgres permite só uma reserva ativa por quadra, dia e
  horário. Em pedidos simultâneos, um vence e os outros recebem `409 slot_taken`. A regra vale mesmo com
  várias instâncias da API.
- **Prazo de 10 minutos:** é conferido pelo relógio do banco em cada consulta e escrita. Não depende de
  tarefa agendada, então o horário fica livre no instante do vencimento.
- **"Amanhã":** calculado no fuso `America/Sao_Paulo`.
- **Mais de uma quadra:** um organizador pode reservar várias, inclusive no mesmo horário. O sistema
  alerta e pede confirmação, mas não bloqueia. Enquanto o alerta está aberto, nada é gravado.
- **Papéis:** `atendente` vê as reservas e confirma pagamentos; `admin` também cancela reservas e
  gerencia usuários. O papel é lido do banco a cada requisição, então mudanças valem na hora.

Regras, contrato da API e critérios de aceite: [docs/ESPECIFICACAO.md](docs/ESPECIFICACAO.md).

## Decisões e limites

- A API usa **Python com Flask**, em vez do Ruby pedido no enunciado.
- O enunciado cita uma quadra e deixa login de fora. Incluí duas quadras de exemplo e login só para a
  equipe; o cliente reserva sem login.
- Não há pagamento: a equipe confirma manualmente.
- O cliente é reconhecido por um cookie anônimo. Em outro navegador, o alerta de múltiplas reservas não aparece.
- Não há limite de requisições. Em produção, eu incluiria um, para ninguém prender a grade inteira por 10 minutos.
- As credenciais do `.env.example` são só para desenvolvimento.

## Estrutura

```
backend/    API Flask, migrações e testes
frontend/   Tela em Next.js e testes
docs/       Especificação e contrato
compose.yaml
```
