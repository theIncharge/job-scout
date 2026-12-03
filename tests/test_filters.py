import unittest

from jobscout import filters


def prefs(home="India", abroad="sponsorship", cities=("Bengaluru",)):
    return {"location": {"home_country": home, "priority_cities": list(cities), "abroad": abroad,
                         "include_remote": True, "include_rest_of_country": True},
            "title_include": ["engineer"], "title_exclude": ["intern"]}


class LocationTests(unittest.TestCase):
    def bucket(self, location, **kw):
        return filters.location_bucket(location, prefs(**kw))

    def test_priority_city_beats_home_country(self):
        self.assertEqual(self.bucket("Bengaluru, India"), "priority_city")
        self.assertEqual(self.bucket("Pune, India"), "home")

    def test_remote_depends_on_home_country(self):
        self.assertEqual(self.bucket("Remote - APAC"), "remote")
        self.assertEqual(self.bucket("Remote - APAC", home="Germany", cities=()), "abroad")
        self.assertEqual(self.bucket("Remote - Europe", home="Germany", cities=()), "remote")
        self.assertEqual(self.bucket("Remote - California", home="USA", cities=()), "home")

    def test_remote_limited_elsewhere_is_abroad(self):
        self.assertEqual(self.bucket("Remote - California"), "abroad")

    def test_other_countries_and_us_state_codes(self):
        for location in ("Remote - Estonia", "Distributed | Raleigh, NC", "Remote - GA"):
            self.assertEqual(self.bucket(location, home="Germany", cities=()), "abroad", location)

    def test_abroad_can_be_turned_off(self):
        self.assertIsNone(self.bucket("Berlin, Germany", abroad="none"))


class SponsorshipTests(unittest.TestCase):
    def test_offered(self):
        self.assertEqual(filters.sponsorship("We offer visa sponsorship and relocation."), "yes")

    def test_refused(self):
        self.assertEqual(filters.sponsorship("This role is not eligible for visa sponsorship."), "no")
        self.assertEqual(filters.sponsorship("Relocation assistance will not be provided."), "no")

    def test_silent(self):
        self.assertEqual(filters.sponsorship("Great team, interesting problems."), "unknown")

    def test_abroad_job_needs_sponsorship(self):
        job = {"title": "Backend Engineer", "location": "Berlin, Germany", "description": "Nice office."}
        self.assertFalse(filters.evaluate(job, prefs())[1])
        job["description"] = "Visa sponsorship is available."
        self.assertTrue(filters.evaluate(job, prefs())[1])
        job["description"] = "Nice office."
        self.assertTrue(filters.evaluate(job, prefs(abroad="any"))[1])


if __name__ == "__main__":
    unittest.main()
