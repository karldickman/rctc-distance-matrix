#!/usr/bin/env python

from argparse import ArgumentParser
from datetime import datetime
from math import floor
from typing import List, Tuple

from dotenv import load_dotenv
from pandas import DataFrame, read_csv # type: ignore

from DistanceMatrixCaller import Accuracy, distance_matrix_caller_from_env, DistanceMatrixCaller, EndOfTrip, LngLat

def fetch_coordinates(caller: DistanceMatrixCaller, addresses_df: DataFrame, accuracy: Accuracy) -> DataFrame:
    if set(["longitude", "latitude"]).issubset(addresses_df.columns):
        coordinates: List[LngLat] = [(float(row["longitude"]), float(row["latitude"])) for _, row in addresses_df.iterrows()] # type: ignore
        addresses_df["coordinates"] = coordinates
    else:
        addresses: List[str] = addresses_df["address"].to_list()
        geocoded_addresses = caller.geocode(addresses, accuracy)
        addresses_df = addresses_df.merge(geocoded_addresses, how = "left", on = ["address"])
    return addresses_df

def get_coordinates(data: DataFrame) -> List[LngLat]:
    # Convert coordinates to LngLat
    coordinates: List[LngLat] = data["coordinates"].to_list()
    return list(set(coordinates))

def estimate_cost(caller: DistanceMatrixCaller, origins: DataFrame, destinations: DataFrame, desired_time: datetime, end_of_trip: EndOfTrip, accuracy: Accuracy) -> Tuple[int, int]:
    origins = fetch_coordinates(caller, origins, accuracy)
    destinations = fetch_coordinates(caller, destinations, accuracy)
    origin_coordinates = get_coordinates(origins)
    destination_coordinates = get_coordinates(destinations)
    return caller.estimate_cost(origin_coordinates, destination_coordinates, desired_time, end_of_trip, accuracy)

def analyze(caller: DistanceMatrixCaller, origins: DataFrame, destinations: DataFrame, desired_time: datetime, end_of_trip: EndOfTrip, accuracy: Accuracy) -> DataFrame:
    origins = fetch_coordinates(caller, origins, accuracy)
    destinations = fetch_coordinates(caller, destinations, accuracy)
    origin_coordinates = get_coordinates(origins)
    destination_coordinates = get_coordinates(destinations)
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
    argument_parser.add_argument("--estimate-cost", action = "store_true", help = "Estimate the cost of the API calls.")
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
    if arguments.estimate_cost:
        count_cached, count_to_fetch = estimate_cost(caller, origins, destinations, desired_time, end_of_trip, "accurate")
        print("Already cached:", count_cached)
        print("To fetch:", count_to_fetch)
        print(f"Estimated cost: ${round(2.0 * count_to_fetch / 1000, 2)}")
        return
    distance_matrix = analyze(caller, origins, destinations, desired_time, end_of_trip, "accurate")
    if arguments.out is None:
        print(distance_matrix)
    else:
        distance_matrix.to_csv(arguments.out, index = False)

if __name__ == "__main__":
    main()