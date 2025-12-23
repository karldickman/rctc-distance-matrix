#!/usr/bin/env python

from argparse import ArgumentParser
from datetime import datetime
from math import floor
from typing import List

from dotenv import load_dotenv
from pandas import DataFrame, read_csv # type: ignore

from DistanceMatrixCaller import Accuracy, distance_matrix_caller_from_env, DistanceMatrixCaller, EndOfTrip, LngLat

def analyze(caller: DistanceMatrixCaller, origins: DataFrame, destinations: DataFrame, desired_time: datetime, end_of_trip: EndOfTrip, accuracy: Accuracy) -> DataFrame:
    # Geocode addresses
    if set(["longitude", "latitude"]).issubset(origins.columns):
        origin_coordinates: List[LngLat] = [(float(row["longitude"]), float(row["latitude"])) for _, row in origins.iterrows()] # type: ignore
        origins["coordinates"] = origin_coordinates
    else:
        origin_addresses: List[str] = origins["address"].to_list()
        geocoded_addresses = caller.geocode(origin_addresses, accuracy)
        origins = origins.merge(geocoded_addresses, how = "left", on = ["address"]) # type: ignore
        # Convert coordinates to LngLat
        origin_coordinates: List[LngLat] = origins["coordinates"].to_list()
    if set(["longitude", "latitude"]).issubset(destinations.columns):
        destination_coordinates: List[LngLat] = [(float(row["longitude"]), float(row["latitude"])) for _, row in destinations.iterrows()] # type: ignore
        destinations["coordinates"] = destination_coordinates
    else:
        destination_addresses: List[str] = destinations["address"].to_list()
        geocoded_addresses = caller.geocode(destination_addresses, accuracy)
        destinations = destinations.merge(geocoded_addresses, how = "left", on = ["address"])
        # Convert coordinates to LngLat
        destination_coordinates: List[LngLat] = destinations["coordinates"].to_list()
    # Call API
    distance_matrix = caller.distance_matrix_chunked(origin_coordinates, destination_coordinates, desired_time, end_of_trip, "accurate")
    # Merge distance matrix with origin and destination
    origins = origins.rename(columns = {
        "address": "origin_address",
        "coordinates": "origin",
    })
    destinations = destinations.rename(columns = {
        "address": "destination_address",
        "coordinates": "destination",
    })
    distance_matrix = origins.merge(distance_matrix, how = "left", on = ["origin"]) # type: ignore
    distance_matrix = distance_matrix.merge(destinations, how = "right", on = ["destination"]) # type: ignore
    distance_matrix = distance_matrix.drop(columns = ["origin", "destination", "longitude", "latitude"]) # type: ignore
    distance_matrix = distance_matrix.rename(columns = {
        "origin_address": "origin",
        "destination_address": "destination",
    })
    return distance_matrix.drop_duplicates()

def main():
    load_dotenv()
    # Arguments
    argument_parser = ArgumentParser()
    argument_parser.add_argument("travel_date", type = str, help = "The date on which to measure travel time")
    argument_parser.add_argument("addresses", nargs = "*")
    argument_parser.add_argument("--origins", type = str, default = "origins.csv", help = "The CSV file containing the origins and their coordinates")
    argument_parser.add_argument("-o", "--out", type = str, help = "The CSV file to which to write the results")
    argument_parser.add_argument("--destinations", type = str, help = "The CSV file containing the destinations and their coordinates")
    trip_end_group = argument_parser.add_mutually_exclusive_group(required = True)
    trip_end_group.add_argument("--arrival-time", type = float, help = "The time of day at which to arrive in decimal hours.")
    trip_end_group.add_argument("--departure-time", type = float, help = "The time of day at which to depart in decimal hours.")
    arguments = argument_parser.parse_args()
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
    if len(arguments.addresses) > 0:
        origins = DataFrame({ "address": arguments.addresses })
    else:
        origins = read_csv(arguments.origins)
    destinations = read_csv(arguments.destinations)
    # Analysis
    caller = distance_matrix_caller_from_env()
    distance_matrix = analyze(caller, origins, destinations, desired_time, end_of_trip, "accurate")
    if arguments.out is None:
        print(distance_matrix)
    else:
        distance_matrix.to_csv(arguments.out, index = False)

if __name__ == "__main__":
    main()