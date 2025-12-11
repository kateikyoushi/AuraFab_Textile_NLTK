# AuraFab Textile Database - Entity Relationship Diagram


```mermaid
erDiagram
    DEPARTMENTS ||--o{ EMPLOYEES : "employs"
    EMPLOYEES ||--o{ ORDERS : "manages"
    EMPLOYEES ||--o{ PRODUCTION_RECORDS : "supervises"
    EMPLOYEES ||--o{ QUALITY_CONTROL : "inspects"

    CUSTOMERS ||--o{ ORDERS : "places"

    PRODUCTS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ INVENTORY : "stored_in"
    PRODUCTS ||--o{ PRODUCTION_RECORDS : "produces"

    ORDERS ||--o{ ORDER_ITEMS : "includes"

    SUPPLIERS ||--o{ INVENTORY : "supplies"

    PRODUCTION_RECORDS ||--|| QUALITY_CONTROL : "inspected_by"

    DEPARTMENTS {
        int department_id PK
        string department_name
        string manager_name
        float budget
    }

    EMPLOYEES {
        int employee_id PK
        string first_name
        string last_name
        int department_id FK
        string position
        date hire_date
        float salary
        string email
    }

    CUSTOMERS {
        int customer_id PK
        string customer_name
        string customer_type
        string contact_person
        string email
        string phone
        string country
        string city
        date registration_date
        float credit_limit
    }

    PRODUCTS {
        int product_id PK
        string product_name
        string category
        string sub_category
        float unit_price
        float cost_price
        string material_type
        int is_eco_friendly
        int stock_quantity
        int reorder_level
    }

    SUPPLIERS {
        int supplier_id PK
        string supplier_name
        string material_supplied
        string country
        string contact_person
        string email
        string phone
        float rating
        float on_time_delivery_rate
    }

    INVENTORY {
        int inventory_id PK
        int product_id FK
        string warehouse_location
        int quantity_on_hand
        date last_restock_date
        int supplier_id FK
    }

    ORDERS {
        int order_id PK
        int customer_id FK
        date order_date
        date delivery_date
        string order_status
        float total_amount
        string payment_status
        int sales_person_id FK
    }

    ORDER_ITEMS {
        int order_item_id PK
        int order_id FK
        int product_id FK
        int quantity
        float unit_price
        float discount_percent
        float line_total
    }

    PRODUCTION_RECORDS {
        int production_id PK
        int product_id FK
        date production_date
        int quantity_produced
        float machine_hours
        float material_waste_kg
        float energy_consumption_kwh
        float downtime_hours
        int supervisor_id FK
    }

    QUALITY_CONTROL {
        int qc_id PK
        int production_id FK
        date inspection_date
        int inspector_id FK
        int defect_count
        int total_inspected
        float defect_rate
        string quality_grade
        string remarks
    }
```


## Database Schema Description

### Core Tables

1. **DEPARTMENTS** - Organizational units within AuraFab
2. **EMPLOYEES** - Staff members across all departments
3. **CUSTOMERS** - Retail, corporate, and wholesale clients
4. **PRODUCTS** - Complete product catalog (fabrics, garments, home textiles)
5. **SUPPLIERS** - Material and raw fabric suppliers

### Transaction Tables

6. **ORDERS** - Customer purchase orders
7. **ORDER_ITEMS** - Individual line items within orders
8. **INVENTORY** - Stock levels and warehouse locations

### Operations Tables

9. **PRODUCTION_RECORDS** - Manufacturing metrics and outputs
10. **QUALITY_CONTROL** - Product inspection and quality assurance

### Key Business Intelligence Queries Supported

- Total sales by product category
- Revenue by customer type and region
- Production efficiency metrics (waste, downtime, energy)
- Quality control defect rates by product
- Top performing salespeople
- Inventory turnover analysis
- Supplier performance ratings
- Employee productivity by department
- Profit margins by product line
- Customer lifetime value analysis
