"""Safely check DeepSight's actual PostgreSQL duplicate-insert function.

Run inside the data_processor Docker image using `python -m
src.test_piracy_db_duplicate`, after copying this file into data_processor/src.
This picks an ID that already exists. ON CONFLICT DO NOTHING should prevent
any new row. Does not import or run src.data / its RabbitMQ worker.
"""

from contextlib import closing
from psycopg2.extras import RealDictCursor
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from db_access import DB_Access

def get_one_and_count(db):
    with closing(db.get_db_connection()) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('''
                SELECT incident_id, source_id, location_id, hash_id,
                       incident_date, report_date, latitude, longitude,
                       attack_type, vessel_type, vessel_name,
                       threat_level, violence_level, deaths, injuries,
                       description, parser_confidence, parsed_at
                  FROM piracy_incidents
                 ORDER BY incident_id
                 LIMIT 1
            ''')
            record = cur.fetchone()
            cur.execute('SELECT COUNT(*) FROM piracy_incidents')
            count = cur.fetchone()['count']
    return record, count


def read_count(db):
    with closing(db.get_db_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT COUNT(*) FROM piracy_incidents')
            return cur.fetchone()[0]


def main():
    db = DB_Access()
    record, before = get_one_and_count(db)
    if record is None:
        raise RuntimeError('No piracy incidents exist; nothing to test.')

    data = {
        'incident_date': record['incident_date'],
        'report_date': record['report_date'],
        'location': {
            'latitude': record['latitude'],
            'longitude': record['longitude'],
        },
        'attack_type': record['attack_type'],
        'vessel_type': record['vessel_type'],
        'vessel_name': record['vessel_name'],
        'threat_level': record['threat_level'],
        'violence_level': record['violence_level'],
        'deaths': record['deaths'],
        'injuries': record['injuries'],
        'description': record['description'],
        'parser_confidence': record['parser_confidence'],
    }

    # Reuse the EXISTING incident ID. The INSERT must be skipped.
    result = db.insert_piracy_data(
        record['source_id'],
        record['location_id'],
        record['hash_id'],
        record['incident_id'],
        data,
        record['parsed_at'].timestamp() if record['parsed_at'] else None,
    )
    after = read_count(db)

    print('Method result:', repr(result))
    print('Incident count before:', before)
    print('Incident count after:', after)
    if result is not False or before != after:
        raise AssertionError('Expected False and an unchanged incident count')
    print('PASS: Existing incident skipped; no new piracy row inserted.')


if __name__ == '__main__':
    main()
