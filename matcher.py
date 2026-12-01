import math


def calculate_distance(location1, location2):
    """
    Temporary distance helper.

    For now, we compare location names.
    Later, this can be replaced with a real
    map/geocoding API.
    """

    if not location1 or not location2:
        return 999

    location1 = location1.lower().strip()
    location2 = location2.lower().strip()

    if location1 == location2:
        return 0

    return 999


def skill_match(worker_skill, job_skill):
    """
    Checks how closely the worker's skill
    matches the job's required skill.
    """

    if not worker_skill or not job_skill:
        return 0

    worker_skill = worker_skill.lower().strip()
    job_skill = job_skill.lower().strip()

    if worker_skill == job_skill:
        return 1

    if worker_skill in job_skill or job_skill in worker_skill:
        return 0.8

    return 0


def experience_match(worker_experience, required_experience):
    """
    Gives a score based on experience.
    """

    if worker_experience is None:
        return 0.5

    try:
        worker_experience = float(worker_experience)
        required_experience = float(required_experience)

        if worker_experience >= required_experience:
            return 1

        if worker_experience > 0:
            return 0.5

        return 0

    except (ValueError, TypeError):
        return 0.5


def pay_match(worker_min_pay, job_pay):
    """
    Checks whether the job meets the worker's
    minimum expected pay.
    """

    if worker_min_pay is None or job_pay is None:
        return 0.5

    try:
        worker_min_pay = float(worker_min_pay)
        job_pay = float(job_pay)

        if job_pay >= worker_min_pay:
            return 1

        return 0

    except (ValueError, TypeError):
        return 0.5


def calculate_match_score(worker, job):
    """
    Calculates an overall match score.

    Worker and job are dictionaries, so the values
    can come from dynamic input instead of being
    hard-coded.
    """

    skill_score = skill_match(
        worker.get("skill"),
        job.get("required_skill")
    )

    experience_score = experience_match(
        worker.get("experience"),
        job.get("min_experience", 0)
    )

    pay_score = pay_match(
        worker.get("minimum_pay"),
        job.get("pay")
    )

    location_score = 0.5

    if worker.get("location") and job.get("location"):
        distance = calculate_distance(
            worker.get("location"),
            job.get("location")
        )

        if distance == 0:
            location_score = 1

    total_score = (
        skill_score * 0.45 +
        experience_score * 0.20 +
        pay_score * 0.20 +
        location_score * 0.15
    )

    return round(total_score * 100, 2)


def find_matches(worker, jobs, minimum_score=30):
    """
    Finds and ranks the best jobs for a worker.
    """

    matches = []

    for job in jobs:
        score = calculate_match_score(worker, job)

        if score >= minimum_score:
            match = job.copy()
            match["match_score"] = score

            matches.append(match)

    matches.sort(
        key=lambda job: job["match_score"],
        reverse=True
    )

    return matches