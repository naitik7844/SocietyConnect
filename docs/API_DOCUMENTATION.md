# SocietyConnect Route & API Reference

All routes verified against the implementation files in `app/routes/`.

---

## 1. Authentication Blueprint (`app/routes/auth.py` — prefix: `/auth`)

| Method | Endpoint | Description | Access | Success Response |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/auth/login` | Display login form | Public | HTML Form |
| `POST` | `/auth/login` | Authenticate user credentials & establish session | Public | Redirect to `/dashboard` |
| `GET` | `/auth/register` | Display registration form with searchable country selector | Public | HTML Form |
| `POST` | `/auth/register` | Register new resident account (status set to `Pending`) | Public | Redirect to `/auth/login` |
| `GET` | `/auth/logout` | Terminate user session | Authenticated | Redirect to `/auth/login` |

---

## 2. Public Home Blueprint (`app/routes/home.py` — no prefix)

| Method | Endpoint | Description | Access | Success Response |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | Render glassmorphic landing page | Public | HTML (`landing/landing.html`) |

---

## 3. Dashboard Blueprint (`app/routes/dashboard.py` — prefix: `/dashboard`)

| Method | Endpoint | Description | Access | Success Response |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/dashboard/` | Role-based dashboard view (Admin, Security, or Resident) | Authenticated | HTML Dashboard |

---

## 4. Resident Management (`app/routes/resident.py` — prefix: `/resident`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/resident/` | List all registered residents (supports `?q=` search) | Admin |
| `GET` | `/resident/add` | Display resident registration form | Admin |
| `POST` | `/resident/add` | Provision new user account & flat assignment | Admin |
| `GET` | `/resident/edit/<resident_id>` | Display resident edit form | Admin |
| `POST` | `/resident/edit/<resident_id>` | Update resident details | Admin |
| `POST` | `/resident/delete/<resident_id>` | Remove resident profile & free occupied flat | Admin |

---

## 5. Visitor Logging (`app/routes/visitor.py` — prefix: `/visitor`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/visitor/` | List active & past visitors | Admin, Security |
| `GET` | `/visitor/add` | Display visitor check-in form | Admin, Security |
| `POST` | `/visitor/add` | Log visitor entry with name, phone, flat destination | Admin, Security |
| `POST` | `/visitor/checkout/<visitor_id>` | Timestamp visitor departure | Admin, Security |

---

## 6. Complaints & Maintenance Triage (`app/routes/complaint.py` — prefix: `/complaint`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/complaint/` | List complaints (Admin sees all; Resident sees own) | Authenticated |
| `GET` | `/complaint/add` | Display complaint filing form | Resident, Owner |
| `POST` | `/complaint/add` | Submit complaint ticket | Resident, Owner |
| `GET` | `/complaint/<complaint_id>` | View complaint detail, timeline & audit history | Authenticated |
| `POST` | `/complaint/assign/<complaint_id>` | Assign staff member to complaint | Admin |
| `POST` | `/complaint/resolve/<complaint_id>` | Mark complaint as resolved with resolution notes | Admin, Assigned Staff |

---

## 7. Maintenance & Billing (`app/routes/maintenance.py` — prefix: `/maintenance`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/maintenance/` | View ledger of maintenance invoices | Authenticated |
| `GET` | `/maintenance/add_bill` | Display invoice generation form | Admin |
| `POST` | `/maintenance/add_bill` | Issue individual or bulk bills across a tower | Admin |
| `POST` | `/maintenance/pay/<bill_id>` | Record simulated bill payment | Authenticated |

---

## 8. Notice Board (`app/routes/notice.py` — prefix: `/notice`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/notice/` | View society notices | Authenticated |
| `GET` | `/notice/add` | Display notice creation form | Admin |
| `POST` | `/notice/add` | Publish society announcement | Admin |
| `POST` | `/notice/delete/<notice_id>` | Delete announcement | Admin |

---

## 9. Staff Directory (`app/routes/staff.py` — prefix: `/staff`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/staff/` | List all staff members grouped by department | Admin |
| `GET` | `/staff/add` | Display staff registration form | Admin |
| `POST` | `/staff/add` | Register new staff member | Admin |
| `GET` | `/staff/edit/<staff_id>` | Display staff update form | Admin |
| `POST` | `/staff/edit/<staff_id>` | Update staff designation and salary | Admin |

---

## 10. Vehicle Registry (`app/routes/vehicle.py` — prefix: `/vehicle`)

| Method | Endpoint | Description | Access |
| :--- | :--- | :--- | :--- |
| `GET` | `/vehicle/` | List registered vehicles across all flats | Admin |
| `GET` | `/vehicle/add` | Display vehicle registration form | Admin |
| `POST` | `/vehicle/add` | Register vehicle with parking slot assignment | Admin |
| `GET` | `/vehicle/edit/<vehicle_id>` | Display vehicle update form | Admin |
| `POST` | `/vehicle/edit/<vehicle_id>` | Update vehicle attributes or parking slot | Admin |
| `POST` | `/vehicle/delete/<vehicle_id>` | Remove registered vehicle | Admin |

