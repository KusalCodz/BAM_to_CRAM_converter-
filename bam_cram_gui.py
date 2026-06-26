#!/usr/bin/env python3

from pathlib import Path
import subprocess
import shutil
import zipfile

# ==========================
# CONFIGURATION
# ==========================

DEFAULT_PARENT_DIR = "/common_disk/wes_wgs_bge/wes"
REFERENCE = "/home/common/reference_genome/hg38.fa"
THREADS = 8

# ==========================
# HELPER FUNCTIONS
# ==========================

def run_cmd(cmd):
    print(f"\n[RUNNING] {' '.join(cmd)}")
    subprocess.run(cmd, check=True)

def ask_yes_no(question, default="y"):
    answer = input(f"{question} [{default}/n]: ").strip().lower()

    if answer == "":
        answer = default

    return answer == "y"

def verify_cram(cram_file):
    subprocess.run(
        ["samtools", "quickcheck", str(cram_file)],
        check=True
    )

def create_zip_archive(source_folder, archive_name, files_to_zip):
    archive_name = archive_name.strip()

    if not archive_name.lower().endswith(".zip"):
        archive_name = f"{archive_name}.zip"

    zip_path = source_folder / archive_name

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in files_to_zip:
            archive.write(
                file_path,
                arcname=file_path.relative_to(source_folder)
            )

    print(f"Created ZIP archive: {zip_path}")
    return zip_path

def convert_bam_to_cram(bam_file):

    bam_file = Path(bam_file)

    cram_file = bam_file.with_suffix(".cram")

    print(f"\nProcessing BAM:")
    print(bam_file)

    # BAM -> CRAM
    run_cmd([
        "samtools",
        "view",
        "-@",
        str(THREADS),
        "-C",
        "-T",
        REFERENCE,
        "-o",
        str(cram_file),
        str(bam_file)
    ])

    # CRAM index
    run_cmd([
        "samtools",
        "index",
        str(cram_file)
    ])

    # Verify CRAM
    verify_cram(cram_file)

    return cram_file

# ==========================
# MAIN
# ==========================

print("\n=================================")
print(" BAM ARCHIVE TOOL ")
print("=================================\n")

parent_input = input(
    f"\nParent directory [{DEFAULT_PARENT_DIR}]: "
).strip()

parent = Path(parent_input or DEFAULT_PARENT_DIR)

if not parent.exists():
    print(f"ERROR: Folder not found: {parent}")
    exit()

folders = sorted([
    f for f in parent.iterdir()
    if f.is_dir()
])

if not folders:
    print("No sample folders found.")
    exit()

print("Available sample folders:\n")

for i, folder in enumerate(folders, start=1):
    print(f"[{i}] {folder.name}")

selection = input(
    "\nSelect folders (example: 1,3,5): "
).strip()

try:

    selected_indices = [
        int(x.strip()) - 1
        for x in selection.split(",")
    ]

    selected_folders = [
        folders[i]
        for i in selected_indices
    ]

except Exception:
    print("Invalid selection.")
    exit()

print("\nSelected folders:\n")

for folder in selected_folders:
    print(folder.name)

archive_dir = input(
    "\nArchive destination folder: "
).strip()

archive_dir = Path(archive_dir)

archive_dir.mkdir(
    parents=True,
    exist_ok=True
)

delete_bam = ask_yes_no(
    "Delete BAM after successful CRAM conversion?",
    "n"
)

delete_bai = ask_yes_no(
    "Delete BAM index (.bai)?",
    "n"
)

zip_files = ask_yes_no(
    "Zip additional files (.vcf, .csv, .doc/.docx, .xls/.xlsx) for each selected folder?",
    "y"
)

zip_archive_name = "other_files"

if zip_files:
    zip_archive_name = input(
        "ZIP archive name [other_files]: "
    ).strip() or "other_files"

move_folder = ask_yes_no(
    "Move processed folder to archive?",
    "y"
)

# ==========================
# PROCESS
# ==========================

for sample_folder in selected_folders:

    print("\n---------------------------------")
    print(f"Processing folder: {sample_folder.name}")
    print("---------------------------------")

    bam_files = list(
        sample_folder.rglob("*.bam")
    )

    if not bam_files:
        print("No BAM files found.")
        continue

    success = True

    files_to_zip = []

    if zip_files:
        allowed_extensions = {
            ".vcf",
            ".csv",
            ".doc",
            ".docx",
            ".xls",
            ".xlsx",
            ".xlsm",
            ".odt"
        }

        files_to_zip = [
            file_path for file_path in sample_folder.rglob("*")
            if file_path.is_file()
            and file_path.suffix.lower() in allowed_extensions
        ]

        if files_to_zip:
            create_zip_archive(
                sample_folder,
                zip_archive_name,
                files_to_zip
            )
        else:
            print("No matching files found to archive.")

    for bam_file in bam_files:

        try:

            cram_file = convert_bam_to_cram(
                bam_file
            )

            print(
                f"SUCCESS: {bam_file.name} -> {cram_file.name}"
            )

            if delete_bam:

                bam_file.unlink(
                    missing_ok=True
                )

                print(
                    f"Deleted BAM: {bam_file.name}"
                )

            if delete_bai:

                bai_file = Path(
                    str(bam_file) + ".bai"
                )

                if bai_file.exists():

                    bai_file.unlink()

                    print(
                        f"Deleted BAI: {bai_file.name}"
                    )

        except Exception as e:

            success = False

            print(
                f"\nERROR processing {bam_file}"
            )

            print(e)

    # Move folder only if all BAMs succeeded
    if success and move_folder:

        destination = archive_dir / sample_folder.name

        print(
            f"\nMoving folder:"
        )

        print(
            f"{sample_folder}"
        )

        print(
            f"-> {destination}"
        )

        shutil.move(
            str(sample_folder),
            str(destination)
        )

print("\n=================================")
print(" ARCHIVE COMPLETE ")
print("=================================\n")