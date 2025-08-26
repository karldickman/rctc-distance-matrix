#!/usr/bin/env python

from argparse import ArgumentParser
from datetime import datetime
from math import floor
from typing import List

from dotenv import load_dotenv
from pandas import DataFrame, read_csv # type: ignore

from DistanceMatrixCaller import Accuracy, distance_matrix_caller_from_env, DistanceMatrixCaller, LngLat

def analyze(caller: DistanceMatrixCaller, origins: DataFrame, destinations: DataFrame, arrival_time: datetime, accuracy: Accuracy) -> DataFrame:
    # Geocode addresses
    origin_addresses: List[str] = origins["address"].to_list()
    geocoded_addresses = caller.geocode(origin_addresses, accuracy)
    origins = origins.merge(geocoded_addresses, how = "left", on = ["address"]) # type: ignore
    # Convert coordinates to LngLat
    origin_coordinates: List[LngLat] = origins["coordinates"].to_list()
    destination_coordinates: List[LngLat] = [(float(row["longitude"]), float(row["latitude"])) for _, row in destinations.iterrows()] # type: ignore
    destinations["coordinates"] = destination_coordinates
    # Call API
    distance_matrix = caller.distance_matrix_chunked(origin_coordinates, destination_coordinates, arrival_time, "accurate")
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
    argument_parser.add_argument("travel_date", type = str, default = "2024-07-13", help = "The date on which to measure travel time")
    argument_parser.add_argument("addresses", nargs = "*")
    argument_parser.add_argument("--origins", type = str, default = "origins.csv", help = "The CSV file containing the origins and their coordinates")
    argument_parser.add_argument("-o", "--out", type = str, help = "The CSV file to which to write the results")
    argument_parser.add_argument("--destinations", type = str, default = "destinations.csv", help = "The CSV file containing the destinations and their coordinates")
    argument_parser.add_argument("--arrival-time", type = float, default = 8.0, help = "The time of day at which to arrive in decimal hours.")
    arguments = argument_parser.parse_args()
    travel_date = datetime.fromisoformat(arguments.travel_date)
    arrival_time = datetime(travel_date.year, travel_date.month, travel_date.day, floor(arguments.arrival_time), int(60 * (arguments.arrival_time - floor(arguments.arrival_time))))
    if len(arguments.addresses) > 0:
        origins = DataFrame({ "address": arguments.addresses })
    else:
        origins = read_csv(arguments.origins)
    destinations = read_csv(arguments.destinations)
    # Analysis
    caller = distance_matrix_caller_from_env()
    distance_matrix = analyze(caller, origins, destinations, arrival_time, "accurate")
    if arguments.out is None:
        print(distance_matrix)
    else:
        distance_matrix.to_csv(arguments.out, index = False)

if __name__ == "__main__":
    main()