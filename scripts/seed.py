"""Create a demo vector bucket + index and put random vectors. Run it yourself:

    uv run python scripts/seed.py --profile my-profile --region us-east-1 --yes
"""

import argparse
import random
import sys

import boto3

GENRES = ["scifi", "drama", "comedy", "fantasy", "thriller"]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--profile")
    p.add_argument("--region", default="us-east-1")
    p.add_argument("--bucket", default="s3vecui-demo")
    p.add_argument("--index", default="movies")
    p.add_argument("--dimension", type=int, default=64)
    p.add_argument("--count", type=int, default=200)
    p.add_argument("--yes", action="store_true", help="actually create resources in AWS")
    a = p.parse_args()
    if not a.yes:
        print("Dry run. Pass --yes to create resources.", file=sys.stderr)
        print(f"Would create bucket {a.bucket}, index {a.index} ({a.dimension}d cosine)")
        print(f"and put {a.count} random vectors")
        return
    s3v = boto3.Session(profile_name=a.profile).client("s3vectors", region_name=a.region)
    try:
        s3v.create_vector_bucket(vectorBucketName=a.bucket)
        print("created bucket", a.bucket)
    except s3v.exceptions.ConflictException:
        print("bucket exists", a.bucket)
    try:
        s3v.create_index(
            vectorBucketName=a.bucket,
            indexName=a.index,
            dataType="float32",
            dimension=a.dimension,
            distanceMetric="cosine",
            metadataConfiguration={"nonFilterableMetadataKeys": ["synopsis"]},
        )
        print("created index", a.index)
    except s3v.exceptions.ConflictException:
        print("index exists", a.index)
    rng = random.Random(42)
    vectors = [
        {
            "key": f"movie-{i:04d}",
            "data": {"float32": [rng.gauss(0, 1) for _ in range(a.dimension)]},
            "metadata": {
                "title": f"Movie {i}",
                "genre": rng.choice(GENRES),
                "year": rng.randint(1980, 2025),
                "rating": round(rng.uniform(1, 10), 1),
                "synopsis": f"Synopsis text for movie {i} that is not filterable.",
            },
        }
        for i in range(a.count)
    ]
    for i in range(0, len(vectors), 500):
        s3v.put_vectors(vectorBucketName=a.bucket, indexName=a.index, vectors=vectors[i : i + 500])
    print("put", len(vectors), "vectors")


if __name__ == "__main__":
    main()
