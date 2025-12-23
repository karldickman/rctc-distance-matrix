#!/usr/bin/env python

from argparse import ArgumentParser

from dotenv import load_dotenv
from pandas import concat, read_csv, Series # type: ignore

from DistanceMatrixCaller import distance_matrix_caller_from_env

def main():
    load_dotenv()
    # Parse arguments
    argument_parser = ArgumentParser()
    argument_parser.add_argument("address", nargs = "*")
    argument_parser.add_argument("-f", "--file", help = "File containing addresses to geocode")
    argument_parser.add_argument("-o", "--out", help = "Desired output file path")
    arguments = argument_parser.parse_args()
    # Call API
    caller = distance_matrix_caller_from_env()
    if not arguments.file:
        response = caller.geocode(arguments.address, "accurate")
        print(response["coordinates"][0]) # type: ignore
        return
    address_df = read_csv(arguments.file)
    address_list: "list[str]" = address_df["address"].to_list()
    geocoded = caller.geocode(address_list, "accurate")
    coordinates = geocoded["coordinates"].apply(Series) # type: ignore
    coordinates.columns = ["longitude", "latitude"]
    geocoded = concat([geocoded, coordinates], axis = 1)
    geocoded = geocoded.drop(columns = ["coordinates"])
    geocoded = address_df.merge(geocoded, on = ["address"], how = "left")
    if arguments.out:
        geocoded.to_csv(arguments.out, index = False)
    else:
        print(geocoded)

if __name__ == "__main__":
    main()