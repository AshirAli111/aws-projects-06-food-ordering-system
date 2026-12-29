# Food Ordering (AWS serverless)

CDK v2 / TypeScript infrastructure, Python 3.12 Lambda (`lambdas/food_ordering.py`, UI in `lambdas/dashboard.html`).

Browser -> Lambda Function URL -> Lambda -> DynamoDB (2 tables)

## Routes

- Public: `GET /api/menu`, `POST /api/orders`, `GET /api/status/{code}`
- Admin: `GET /api/orders`, `POST /api/progress`, `POST /api/menu` and related delete routes

Admin routes need the header `x-admin-token`; the page sends it after you unlock Admin.

## Run, test, deploy

```bash
npm install
npm run build
npm test
npm run test:lambda
npx cdk bootstrap -c adminToken=<your-secret>   # first time only
npx cdk deploy food-ordering-stack -c adminToken=<your-secret>
```

The token must be at least 12 characters. The deploy prints `AppUrl`.

## Notes

- Cash on delivery only. One dish per order. No rate limit.
