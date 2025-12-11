# AuraFab Textile BI: English to SQL

This Streamlit application provides a natural language interface to query the AuraFab Textile database. It translates business questions into SQL queries using either a rule-based NLTK approach or an optional LLM-based translator powered by OpenAI.

## Features

- **Natural Language Queries**: Ask questions in plain English about sales, inventory, production, and more.
- **Rule-based Translation**: Uses NLTK for keyword matching and SQL generation.
- **LLM Support**: Optional integration with OpenAI's GPT models for more complex queries (requires API key).
- **Automatic Visualizations**: Generates appropriate charts (bar, line, etc.) based on query results.
- **Database Schema**: Based on a comprehensive ERD for AuraFab Textile operations.

## Installation

1. Clone this repository:
   ```
   git clone <repository-url>
   cd <repository-directory>
   ```

2. Install the required dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Ensure the SQLite database file `aurafab_textile.db` is present in the project directory. If not, you may need to generate or obtain the database file separately.

## Usage

1. Run the Streamlit app:
   ```
   streamlit run app.py
   ```

2. Open your browser to the provided URL (usually `http://localhost:8501`).

3. Enter a business question in the text box or select from the example questions.

4. Choose the translation mode: Rule-based or LLM-assisted (if you have an OpenAI API key).

5. Click "Translate and Run Query" to see the generated SQL, results table, and visualization.

## Example Questions

- Total sales by product category
- Top 10 customers by total sales
- Count of orders by order status
- Average defect rate by quality grade
- Inventory levels by warehouse

## Database Schema

The app queries a SQLite database with the following main tables:
- departments, employees, customers, products, suppliers
- orders, order_items, inventory, production_records, quality_control

Refer to the ERD in the app for detailed relationships and columns.

## Deployment

This app is designed for deployment on Streamlit Cloud or similar platforms:

1. Push your code to a GitHub repository.
2. Connect the repository to Streamlit Cloud.
3. Ensure the `aurafab_textile.db` file is included in your repository (or use a cloud database).
4. Set any necessary secrets (e.g., OpenAI API key) in the deployment settings.

## Requirements

- Python 3.7+
- Streamlit
- Pandas
- NLTK
- OpenAI (optional, for LLM mode)

## License

[Add your license here]

## Contributing

[Add contribution guidelines here]