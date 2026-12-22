"""Preserve source patient records and group them by emergency call for reporting."""
import csv
import io
from zipfile import ZipFile

SOURCE = "rawalpindi-rta"
VEHICLES = dict(zip(
    "BicycleInvovled BikesInvolved BusesInvolved CarsInvolved CartInvovled RickshawsInvolved TractorInvovled TrainsInvovled TrucksInvolved VansInvolved OthersInvolved".split(),
    "Bicycles Bikes Buses Cars Carts Rickshaws Tractors Trains Trucks Vans Other".split(),
))


def records(payload):
    with ZipFile(io.BytesIO(payload)) as archive, archive.open("RTA.csv") as file:
        yield from csv.DictReader(io.TextIOWrapper(file, encoding="utf-8-sig"))


def load(loader, path):
    columns = ["EcNumber","Year","Month","Date","Day","Nature of Weekday","Time","Season","Light","CallTime","Weather","TotalPatientsInEmergency","Gender","Age Range","responsetime","EducationTitle","ACCLASS","InjuryType","Cause","PatientStatus",*VEHICLES]
    def rows():
        for n, row in enumerate(records(path.read_bytes()),1):
            if not row["EcNumber"] or not row["CallTime"]:
                raise ValueError(f"Missing emergency identifier at row {n}")
            yield (n,SOURCE,loader.month(int(row["Year"]),int(row["Month"])),
                   *(None if row[k] in ("NULL","") else row[k] for k in columns))
    loader.conn.executemany("INSERT INTO Fact_Rawalpindi VALUES (" + ",".join(["?"]*(3+len(columns))) + ")", rows())
    if loader.conn.execute("""SELECT 1 FROM Fact_Rawalpindi GROUP BY emergency_number,call_time
        HAVING COUNT(DISTINCT cause)>1 OR COUNT(DISTINCT cars)>1 LIMIT 1""").fetchone():
        raise ValueError("Conflicting call attributes in Rawalpindi records")
