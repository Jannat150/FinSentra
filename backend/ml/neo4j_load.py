"""Optional: load the money-flow graph into Neo4j and list likely mule accounts with Cypher."""
import os

import pandas as pd
from neo4j import GraphDatabase

from .generate import DATA

MULE_QUERY = """
MATCH (s:Account)-[i:PAID]->(m:Account)-[o:PAID]->(c:Account)
WHERE o.ts > i.ts AND o.ts - i.ts < 7200 AND o.amount >= 0.8 * i.amount AND o.amount <= i.amount
RETURN m.id AS account, count(DISTINCT s) AS senders, sum(i.amount) AS received
ORDER BY senders DESC LIMIT 10
"""


def main():
    tx = pd.read_csv(DATA / "transactions.csv")
    with GraphDatabase.driver(os.getenv("NEO4J_URI", "bolt://localhost:7687"),
                              auth=("neo4j", os.environ["NEO4J_PASSWORD"])) as driver:
        driver.execute_query("CREATE CONSTRAINT account_id IF NOT EXISTS FOR (a:Account) REQUIRE a.id IS UNIQUE")
        rows = tx[["txn_id", "payer", "payee", "amount", "ts"]].to_dict("records")
        for i in range(0, len(rows), 5000):
            driver.execute_query("""
                UNWIND $rows AS r
                MERGE (a:Account {id: r.payer}) MERGE (b:Account {id: r.payee})
                MERGE (a)-[p:PAID {txn_id: r.txn_id}]->(b) SET p.amount = r.amount, p.ts = r.ts
            """, rows=rows[i:i + 5000])
        for record in driver.execute_query(MULE_QUERY).records:
            print(record.data())


if __name__ == "__main__":
    main()
