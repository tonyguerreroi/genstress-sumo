from pathlib import Path

import sumolib


ROOT = Path(__file__).resolve().parents[1]

NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


def main():
    net = sumolib.net.readNet(
        str(NET_FILE),
        withPrograms=True,
    )

    junction_ids = [
        "J1",
        "J2",
        "J3",
        "J4",
        "J5",
        "J6",
    ]

    for junction_id in junction_ids:

        tls = net.getTLS(junction_id)

        print()
        print("=" * 80)
        print(f"TRAFFIC LIGHT {junction_id}")
        print("=" * 80)

        programs = tls.getPrograms()

        print(
            "Programs:",
            list(programs.keys())
        )

        for program_id, program in programs.items():

            print()
            print(f"Program: {program_id}")
            print("-" * 80)



            phases = program.getPhases()

            print("Index tens:                       ", "".join(str(i // 10) if i >= 10 else " " for i in range(14)))
            print("Index ones:                       ", "".join(str(i % 10) for i in range(14)))

            for phase_index, phase in enumerate(phases):

                print(
                    f"Phase {phase_index:2d} | "
                    f"duration={phase.duration:6.1f} | "
                    f"state={phase.state}"
                )


if __name__ == "__main__":
    main()