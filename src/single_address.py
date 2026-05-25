#!/usr/bin/env python
from argparse import ArgumentParser
from datetime import datetime
from math import floor
from re import compile as RegEx

from dotenv import load_dotenv

from DistanceMatrixCaller import Accuracy, distance_matrix_caller_from_env, DistanceMatrixCaller, LngLat

coords_regex = RegEx(r"(-?\d*\.\d*),(\s*-?\d*\.\d*)")

def fetch_coordinates(caller: DistanceMatrixCaller, address: str, accuracy: Accuracy) -> LngLat:
    matches = coords_regex.match(address)
    if matches:
        longitude, latitude = matches.groups()
        return float(longitude), float(latitude)
    df = caller.geocode([address], accuracy)
    coords: LngLat = df["coordinates"].to_list()[0]
    return coords

def main():
    load_dotenv()
    # Parse arguments
    argument_parser = ArgumentParser()
    argument_parser.add_argument("origin", type = str, help = "The origin address")
    argument_parser.add_argument("destination", type = str, help = "The destination address")
    argument_parser.add_argument("travel_date", type = str, help = "The date on which to measure travel time")
    trip_end_group = argument_parser.add_mutually_exclusive_group(required = True)
    trip_end_group.add_argument("--arrival-time", type = float, help = "The time of day at which to arrive in decimal hours.")
    trip_end_group.add_argument("--departure-time", type = float, help = "The time of day at which to depart in decimal hours.")
    arguments = argument_parser.parse_args()
    origin: str = arguments.origin
    destination: str = arguments.destination
    travel_date = datetime.fromisoformat(arguments.travel_date)
    desired_time_hr: float
    if arguments.arrival_time:
        desired_time_hr = arguments.arrival_time
        end_of_trip = "arrival"
    elif arguments.departure_time:
        desired_time_hr = arguments.departure_time
        end_of_trip = "departure"
    else:
        argument_parser.error("One of --arrival-time, --departure-time is required.")
    desired_time = datetime(travel_date.year, travel_date.month, travel_date.day, floor(desired_time_hr), int(60 * (desired_time_hr - floor(desired_time_hr))))
    # Call API
    caller = distance_matrix_caller_from_env()
    accuracy: Accuracy = "accurate"
    origin_coordinates = fetch_coordinates(caller, origin, accuracy)
    destination_coordinates = fetch_coordinates(caller, destination, accuracy)
    result = caller.distance_matrix([origin_coordinates], [destination_coordinates], desired_time, end_of_trip, accuracy)
    print(result)

if __name__ == "__main__":
    main()