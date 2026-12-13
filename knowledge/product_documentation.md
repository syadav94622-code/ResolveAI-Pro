
# Business Platform Documentation

## Collection Dashboard

Displays total settled collection amounts.

Data source: Transaction database.

Endpoint: GET /dashboard

## Transaction Records

Stores customer payment transactions.

Transaction statuses:

- SUCCESS
- PENDING
- FAILED

Endpoint: GET /collections

## Dialer System

Allows agents to make outbound customer calls.

Calling permissions depend on active
organisation policies.

Endpoints:

- GET /dialer/config
- POST /dialer/check

## Agent Productivity

Stores calls completed, successful calls
and average note-taking time.

Endpoint: GET /agents

## Existing Notes Workflow

Agents manually write call summaries.

Automated AI summaries are not currently
available in the sample product scope.

## Data

All customers, agents and transactions in
this environment are synthetic demonstration data.
