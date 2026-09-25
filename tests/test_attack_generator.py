import sys
from pathlib import Path



sys.path.append(str(Path(__file__).resolve().parent.parent))
sys.path.append(str(Path(__file__).resolve().parent.parent / "attacks"))



from simulator.simulator import TemperatureControlSystem
from attack_generator import AttackGenerator



def make_generator():
  
    # fresh system each test, no leftover state
    system = TemperatureControlSystem()
    return AttackGenerator(system)



def test_replay_reuses_a_real_sequence_number():
    generator = make_generator()
    attacks = generator.replay_attack(count=10)
    for record in attacks:

      
        # stolen num has to have actually existed before
        assert record["sequence_number"] in generator.used_sequence_numbers
        assert record["attack_type"] == "replay"
        assert record["is_attack"] == 1





def test_unauthorized_comes_from_untrusted_source():
    generator = make_generator()
    attacks = generator.unauthorized_attack(count=10)



    for record in attacks:
        assert record["source"] == "unauthorized_user"
        assert record["authorized"] == 0
        assert record["attack_type"] == "unauthorized"



def test_flooding_produces_many_records_fast():
    generator = make_generator()
    attacks = generator.flooding_attack(count=50)
    # just checking it actually fires that many
    assert len(attacks) == 50
    for record in attacks:
        assert record["attack_type"] == "flooding"
        assert record["source"] == "authorized_user"



def test_all_attack_records_are_labelled_as_attacks():
    generator = make_generator()
    records = (
        generator.replay_attack(count=5)
        + generator.unauthorized_attack(count=5)
        + generator.flooding_attack(count=5)
    )


    for record in records:
        assert record["label"] == "attack"
        assert record["is_attack"] == 1
        # never left blank
        assert record["attack_type"] != "none"

