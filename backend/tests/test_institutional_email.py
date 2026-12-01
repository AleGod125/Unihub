from app.extensions import db
from app.models import Profile, University
from app.services.institutional_email import allocate_email, create_user_with_institutional_email, local_part_base


def test_example_from_the_brief():
    assert local_part_base("Alejandro Junior", "Navarro", "Viloria") == "ajnavarrov"


def test_accents_enye_particles_and_compound_surnames():
    assert local_part_base("María José", "Muñoz", "Ibáñez") == "mjmunozi"
    assert local_part_base("Juan", "De la Hoz", "Navarro") == "jdelahozn"
    assert local_part_base("Óscar", "Pérez", None) == "operez"


def test_never_reuses_an_address_and_picks_the_smallest_free_number(world):
    university = world.university

    def new_user(given, first, second):
        profile = Profile(university_id=university.id, given_names=given, first_surname=first, second_surname=second,
                          document_number=f"{given}{first}{second}"[:20])
        db.session.add(profile)
        db.session.flush()
        return create_user_with_institutional_email(university, profile.id, given, first, second)

    first = new_user("Alejandro Junior", "Navarro", "Viloria")
    second = new_user("Ana Julia", "Navarro", "Vargas")
    assert first.email == "ajnavarrov1@up.edu.co"
    assert second.email == "ajnavarrov2@up.edu.co"
    db.session.commit()

    assert allocate_email(university, "Alejandro Junior", "Navarro", "Viloria") == "ajnavarrov3@up.edu.co"


def test_allocation_is_per_domain(world):
    other = University(name="Otra", short_name="OT", email_domain="otra.edu.co")
    db.session.add(other)
    db.session.commit()
    assert allocate_email(other, "Pedro", "Alfa", None) == "palfa1@otra.edu.co"
    # In up.edu.co palfa1 already exists.
    assert allocate_email(world.university, "Pedro", "Alfa", None) == "palfa2@up.edu.co"
