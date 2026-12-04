import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from sportvision_ai.capture.video_reader import get_video_metadata
from sportvision_ai.pose_video import DEFAULT_MODEL, get_default_model, iter_knee_angles
from sportvision_ai.squat import count_squats


def main() -> None:
    """Analyze a local video and optionally export the results as JSON."""
    parser = argparse.ArgumentParser(
        description="Analyse locale d'une vidéo de squats de profil."
    )
    parser.add_argument("video", type=Path, help="Fichier vidéo à analyser.")
    parser.add_argument(
        "--json", type=Path, dest="output", help="Enregistrer le résultat en JSON."
    )
    parser.add_argument(
        "--model", type=Path, help="Utiliser un fichier de modèle .task local."
    )
    args = parser.parse_args()
    if not args.video.is_file():
        parser.exit(2, f"Vidéo introuvable : {args.video}\n")
    if args.model is not None and not args.model.is_file():
        parser.exit(2, f"Modèle introuvable : {args.model}\n")
    if args.output is not None and args.output.resolve() in {
        args.video.resolve(),
        (args.model or DEFAULT_MODEL).resolve(),
    }:
        parser.exit(
            2,
            "Le rapport doit utiliser un chemin différent de la vidéo et du modèle.\n",
        )

    try:
        metadata = get_video_metadata(args.video)
        if args.model is None and not DEFAULT_MODEL.is_file():
            print(
                "Téléchargement du modèle de pose pour cette première utilisation…",
                file=sys.stderr,
            )
        model = args.model or get_default_model()
        print(f"Analyse de {args.video.name}…", file=sys.stderr)
        result = count_squats(iter_knee_angles(args.video, model))
        if not result.samples:
            raise OSError("Aucune image lisible dans cette vidéo.")

        reliable = result.has_usable_pose
        print(
            f"Suivi du genou exploitable sur {result.usable_fraction:.0%} des images analysées."
        )
        if not reliable:
            print(
                "Suivi insuffisant. Filme de profil, avec les hanches, les genoux et les pieds visibles."
            )
        else:
            print(f"Répétitions complètes détectées : {len(result.repetitions)}")
            for number, rep in enumerate(result.repetitions, start=1):
                descent = (rep.bottom_ms - rep.start_ms) / 1000
                ascent = (rep.end_ms - rep.bottom_ms) / 1000
                print(
                    f"  {number}. À {rep.start_ms / 1000:.1f} s · "
                    f"descente {descent:.2f} s · remontée {ascent:.2f} s · "
                    f"angle minimal estimé {rep.minimum_angle_deg:.0f}°"
                )
            if len(result.repetitions) >= 2:
                deepest_rep = min(
                    result.repetitions, key=lambda rep: rep.minimum_angle_deg
                )
                shallowest_rep = max(
                    result.repetitions, key=lambda rep: rep.minimum_angle_deg
                )
                difference = (
                    shallowest_rep.minimum_angle_deg - deepest_rep.minimum_angle_deg
                )
                if difference >= 15:
                    print(
                        f"À {shallowest_rep.bottom_ms / 1000:.1f} s, le genou se fléchit "
                        f"d'environ {difference:.0f}° de moins qu'à "
                        f"{deepest_rep.bottom_ms / 1000:.1f} s. Compare ces deux passages."
                    )

        if args.output:
            output = {
                "video": args.video.name,
                "metadata": metadata,
                "status": "completed" if reliable else "insufficient_signal",
                "usable_pose_fraction": round(result.usable_fraction, 3),
                "repetition_count": len(result.repetitions) if reliable else None,
                "repetitions": [asdict(rep) for rep in result.repetitions]
                if reliable
                else [],
            }
            with args.output.open("x", encoding="utf-8") as file:
                file.write(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
            print(f"Rapport enregistré dans {args.output}")
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"Analyse impossible : {error}\n")


if __name__ == "__main__":
    main()
