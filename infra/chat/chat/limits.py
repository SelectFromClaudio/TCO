"""Limits per visitor and spending limits, kept in one DynamoDB table.

Money is booked before the model is called and settled afterwards: questions asked at the same
time can never exceed the limit together. If the function dies in between, the booking stays.
No address is stored: only an HMAC with a random key that changes every day.
"""

import hashlib
import hmac
import ipaddress
import os
import random
import time
from datetime import UTC, datetime, timedelta

QUESTIONS_PER_HOUR = 10
DAY_LIMIT = 0.50  # USD
MONTH_LIMIT = 5.00
MICRO = 1_000_000  # DynamoDB counts in whole micro-dollars


class LimitError(Exception):
    """The question is not accepted; the message is the code that the page translates."""


def _expires(now: datetime, days: int) -> dict:
    return {"N": str(int((now + timedelta(days=days)).timestamp()))}


class Limits:
    def __init__(self, client, table: str):
        self.client, self.table = client, table

    def _add(self, key: str, amount: int, expires: dict, highest: int | None = None) -> dict:
        update = {
            "TableName": self.table,
            "Key": {"chiave": {"S": key}},
            "UpdateExpression": "ADD valore :a SET scade = if_not_exists(scade, :s)",
            "ExpressionAttributeValues": {":a": {"N": str(amount)}, ":s": expires},
        }
        if highest is not None:
            update["ConditionExpression"] = "attribute_not_exists(valore) OR valore <= :h"
            update["ExpressionAttributeValues"][":h"] = {"N": str(highest - amount)}
        return update

    def _daily_key(self, now: datetime) -> bytes:
        """The first question of the day creates the key, the others read it."""
        name = {"S": f"chiave#{now:%Y-%m-%d}"}
        found = self.client.get_item(TableName=self.table, Key={"chiave": name}).get("Item")
        if not found:
            item = {"chiave": name, "segreto": {"B": os.urandom(32)}, "scade": _expires(now, 1)}
            try:
                self.client.put_item(
                    TableName=self.table,
                    Item=item,
                    ConditionExpression="attribute_not_exists(chiave)",
                )
                found = item
            except self.client.exceptions.ConditionalCheckFailedException:
                found = self.client.get_item(
                    TableName=self.table, Key={"chiave": name}, ConsistentRead=True
                )["Item"]
        return found["segreto"]["B"]

    def visitor(self, address: str, now: datetime | None = None) -> None:
        now = now or datetime.now(UTC)
        ip = ipaddress.ip_address(address)
        if ip.version == 6:  # one home connection has a whole /64
            ip = ipaddress.ip_network(f"{ip}/64", strict=False).network_address
        code = hmac.new(self._daily_key(now), str(ip).encode(), hashlib.sha256).hexdigest()[:32]
        update = self._add(f"visita#{code}#{now:%H}", 1, _expires(now, 1), QUESTIONS_PER_HOUR)
        try:
            self.client.update_item(**update)
        except self.client.exceptions.ConditionalCheckFailedException:
            raise LimitError("TROPPE_DOMANDE") from None

    def book(self, cost: float, now: datetime | None = None) -> datetime:
        """Reserve the highest cost of a question; returns the moment to pass to settle()."""
        now = now or datetime.now(UTC)
        amount = round(cost * MICRO)
        # The condition on the table accepts the first question of a day whatever it costs.
        if cost > DAY_LIMIT:
            raise LimitError("TETTO_GIORNO")
        items = [
            {"Update": self._add(f"spesa#{now:%Y-%m-%d}", amount, _expires(now, 60), limit)}
            if name == "day"
            else {"Update": self._add(f"spesa#{now:%Y-%m}", amount, _expires(now, 400), limit)}
            for name, limit in (
                ("day", round(DAY_LIMIT * MICRO)),
                ("month", round(MONTH_LIMIT * MICRO)),
            )
        ]
        for attempt in range(6):
            try:
                self.client.transact_write_items(TransactItems=items)
                return now
            except self.client.exceptions.TransactionCanceledException as error:
                day, month = (r["Code"] for r in error.response["CancellationReasons"])
                if month == "ConditionalCheckFailed":
                    raise LimitError("TETTO_MESE") from None
                if day == "ConditionalCheckFailed":
                    raise LimitError("TETTO_GIORNO") from None
                time.sleep(random.uniform(0.02, 0.1) * 2**attempt)  # two questions at once
        raise LimitError("OCCUPATA")

    def settle(self, booked: float, real: float, moment: datetime) -> None:
        """Replace the booking with the real cost, on the day and month of the booking."""
        amount = round(real * MICRO) - round(booked * MICRO)
        for key, days in ((f"{moment:%Y-%m-%d}", 60), (f"{moment:%Y-%m}", 400)):
            self.client.update_item(**self._add(f"spesa#{key}", amount, _expires(moment, days)))
