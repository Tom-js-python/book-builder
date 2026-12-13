# Book Builder

A reusable, data-driven Python toolkit for generating print-ready
illustrated storybooks and colouring books.

Book Builder transforms structured book metadata, manuscript text,
illustrations and supporting content into a formatted and validated
interior PDF suitable for paperback self-publishing platforms such
as Amazon Kindle Direct Publishing (KDP).

## Overview

Creating illustrated books for print involves more than assembling
text and images. Page dimensions, typography, margins, artwork
resolution, font embedding and page ordering must all be considered.

Book Builder automates this process through a configurable
command-line application.

The project originated from a practical need to create a children's
illustrated story and colouring book. Rather than manually formatting
each page in desktop publishing software, Book Builder provides a
reusable publishing workflow driven by structured text files and
artwork assets.

The application separates book content from presentation and
generation logic, allowing multiple books to be produced using the
same software.

## Features

### Book content and layout

- Data-driven book configuration using structured metadata files.
- Manuscript parsing with support for multiline story text and
  illustration descriptions.
- Configurable page dimensions, margins, typography and font sizes.
- Automatic generation of title and copyright pages.
- Illustrated story pages with centred text.
- Single-sided or double-sided illustration printing.
- Optional introductory title illustration.
- Optional Meet the Cats page with a photograph and caption.
- Optional Draw Your Own Adventure activity page.
- Metadata substitution within supporting content.
- Intentional line breaks in titles and story text.

### Artwork and typography

- SVG vector illustration support.
- PNG raster illustration support.
- Proportional image scaling without stretching or cropping.
- Configurable illustration directories.
- Grayscale photograph conversion.
- Configurable photograph brightness and contrast.
- Custom TrueType font registration and embedding.
- Effective raster image resolution calculations.
- Artwork diagnostics and quality reporting.

### Validation and reliability

- Pydantic-based data models and input validation.
- Pre-generation validation of book configuration and required assets.
- Post-generation validation of the resulting PDF.
- Verification of page count and page dimensions.
- Verification of expected blank reverse pages.
- Inspection of PDF metadata and embedded fonts.
- Raster resolution warnings.
- Detection of image elements within SVG sources.
- Atomic publication of validated PDFs.
- Protection against accidental replacement of existing output files.
- Automatic temporary file cleanup.
- Graceful handling of expected errors and keyboard interruptions.

### Command-line interface features

- Configurable input, font and output paths.
- Live page generation progress.
- Colour-coded terminal output.
- Detailed validation and artwork quality reports.
- Build summaries including file size and generation time.
- Non-interactive output suitable for redirected build logs.
- Standardized process exit codes.

## Technology stack

| Technology | Purpose                               |
| ---------- | ------------------------------------- |
| Python     | Application development               |
| Pydantic   | Data modelling and validation         |
| ReportLab  | PDF generation and typography         |
| Pillow     | Raster image processing               |
| svglib     | SVG parsing and rendering             |
| pypdf      | PDF inspection and validation         |
| argparse   | Command-line argument parsing         |
| pytest     | Automated testing                     |
| pytest-cov | Test coverage reporting               |
| Ruff       | Linting and formatting                |
| uv         | Dependency and environment management |

## Requirements

- Python 3.13 or later.
- [uv](https://docs.astral.sh/uv/).
- TrueType font files for the selected interior font.
- Book content and illustration assets organized according to the
  expected directory structure.

The application does not require an external database, web service
or AI API.

## Installation

Clone the repository:

```bash
git clone https://github.com/Tom-js-python/book-builder.git
cd book-builder
```

Install the project and its dependencies:

```bash
uv sync
```

Verify the installation:

```bash
uv run book-builder --version
```

Display the available command-line options:

```bash
uv run book-builder --help
```

## Quick start

Generate an interior PDF from an existing book project:

```bash
uv run book-builder ../Books/TheEnchantedForest
```

By default, the application writes the generated PDF to:

```text
Books/TheEnchantedForest/output/interior.pdf
```

Specify a custom output path:

```bash
uv run book-builder ../Books/TheEnchantedForest \
    --output ./enchanted-forest.pdf
```

Replace an existing PDF:

```bash
uv run book-builder ../Books/TheEnchantedForest --overwrite
```

Specify a custom fonts directory:

```bash
uv run book-builder ../Books/TheEnchantedForest \
    --fonts-dir ../fonts
```

## Book project structure

Book Builder is designed to keep book content separate from the
application source code.

A typical project may be organized as follows:

```text
PublishingProject/
├── book-builder/
│   ├── src/
│   ├── tests/
│   ├── pyproject.toml
│   └── README.md
├── fonts/
│   └── Nunito/
│       ├── Nunito-Regular.ttf
│       ├── Nunito-SemiBold.ttf
│       ├── Nunito-Bold.ttf
│       ├── Nunito-ExtraBold.ttf
│       ├── Nunito-Italic.ttf
│       └── Nunito-BoldItalic.ttf
└── Books/
    └── TheEnchantedForest/
        ├── metadata/
        │   └── metadata.txt
        ├── manuscript/
        │   └── story.txt
        ├── frontmatter/
        │   ├── copyright.txt
        │   └── TitleIllustration.svg
        ├── illustrations_vector/
        │   ├── Image01.svg
        │   ├── Image02.svg
        │   └── Image03.svg
        ├── backmatter/
        │   ├── MeetTheCats.txt
        │   ├── MeetTheCats.png
        │   └── DrawYourOwnAdventure.txt
        └── output/
            └── interior.pdf
```

The backmatter directory and title illustration are optional.
The output directory is created automatically when required.

The font directory must contain the six supported font variants,
using filenames that match the configured font family.

For example, the Nunito font family can be obtained from
[Google Fonts](https://fonts.google.com/specimen/Nunito).

Font files and book assets are managed separately from the
application repository.

## Book metadata

Each book has a `metadata/metadata.txt` file containing configuration
and bibliographic information.

Metadata is represented using human-readable key-value pairs.

The following example describes a fictional three-page storybook
with single-sided SVG illustrations and no optional backmatter.

```text
Series Title: The Magical Adventures
Series Number: 1
Main Title: The Enchanted Forest
Subtitle: A Story and Colouring Book
Author: Example Author
Publication Year: 2026
Edition: First
Language: English
Spelling Convention: Canadian English
Target Age: 6–8
Format: Paperback
Trim Size: 8.5 x 11 inches
Interior Ink: Black and White
Paper: White
Cover Finish: Glossy
Bleed: No Bleed
Total Page Count: 8
Story Page Count: 3
Interior Font: Nunito
Story Font Size: 22 pt
Margins: 0.5 inches
Page Numbers: None
Illustration Placement: Below Story Text
Illustration Printing: Single-Sided
Illustration Directory: illustrations_vector
Illustration Format: SVG
AI-Generated Text: Yes
AI-Generated Illustrations: Yes
ISBN: TBD
Title Illustration: TitleIllustration.svg
```

The total page count includes the title page, copyright page,
story pages, optional backmatter and any blank reverse pages.

Some metadata fields describe publishing characteristics rather
than directly controlling PDF rendering. For example, the cover
finish is recorded as metadata, but cover generation is outside
the current application scope.

### Optional metadata

Additional configuration fields include:

| Field               | Purpose                                             |
| ------------------- | --------------------------------------------------- |
| Title Page Title    | Override title display with intentional line breaks |
| Meet the Cats Photo | Specify the optional photograph filename            |
| Photo Brightness    | Adjust photograph brightness                        |
| Photo Contrast      | Adjust photograph contrast                          |
| Photo Caption       | Provide a caption beneath the photograph            |

The `Title Page Title` field may contain literal `\n` sequences
to specify intentional line breaks. Its wording must otherwise
match the main title.

Photograph brightness and contrast default to `1.0`, representing
no adjustment.

## Manuscript format

The manuscript is stored in `manuscript/story.txt`.

It begins with the book title, followed by numbered story pages.
Each page contains story text and an illustration description.

```text
The Enchanted Forest

Page: 1
Story text: Two little cats lived beside an enchanted forest.
Illustration: Two cats looking towards a forest.

Page: 2
Story text: “Let's explore the forest!” said one of the cats.
They hurried towards the trees.
Illustration: A winding path through the forest.
Tall trees and unusual flowers surround the path.

Page: 3
Story text: At last, they discovered a magical little house.
Illustration: A little house surrounded by glowing flowers.
```

Page numbers must be sequential, beginning with 1.

The manuscript title must match the main title in the metadata,
and the number of story pages must match the configured story
page count.

Both story text and illustration descriptions support multiline
content.

Literal `\n` sequences in story text specify intentional line
breaks in the rendered PDF.

Illustration descriptions document the intended artwork. They
are not printed in the generated PDF or used to generate images.

## Illustration assets

Book Builder supports SVG and PNG illustration files.

Story illustrations use sequential filenames:

```text
Image01.svg
Image02.svg
Image03.svg
```

The illustration directory and file format are controlled by
the following metadata fields:

```text
Illustration Directory: illustrations_vector
Illustration Format: SVG
```

For raster illustrations, use:

```text
Illustration Directory: illustrations
Illustration Format: PNG
```

All story illustrations within a book use the configured format.

SVG is particularly suitable for colouring book line art because
supported vector artwork can be scaled without the resolution
limitations of raster images.

Raster illustrations are inspected to calculate their effective
resolution at the intended printed size.

Book Builder recommends a minimum effective raster resolution
of 300 pixels per inch (PPI).

## Supporting content

Supporting content is stored in plain-text files using a simple
Markdown-inspired format.

Each file begins with a heading, followed by paragraphs separated
by blank lines.

### Copyright page

The copyright page is required and is stored in:

```text
frontmatter/copyright.txt
```

Example:

```text
# ${main_title}

${edition} edition, ${publication_year}

Created by ${author}

Copyright © ${publication_year} ${author}.

ISBN: ${isbn}

Independently published.
```

Metadata placeholders are replaced automatically during book
loading.

Supported placeholders include:

- `${main_title}`
- `${subtitle}`
- `${series_title}`
- `${author}`
- `${publication_year}`
- `${edition}`
- `${isbn}`

The copyright text is supplied by the book creator. Book Builder
does not determine copyright ownership or publishing rights.

### Meet the Cats page

An optional supporting page can be provided using:

```text
backmatter/MeetTheCats.txt
```

Example:

```text
# Meet the Real Cats!

These two cats inspired our magical adventure.

They love exploring new places and spending time together.
```

The page can include a photograph specified by the metadata.
The photograph is converted to grayscale, optionally adjusted
for brightness and contrast, and scaled to fit the page.

### Draw Your Own Adventure page

An optional drawing activity page can be provided using:

```text
backmatter/DrawYourOwnAdventure.txt
```

Example:

```text
# Draw Your Own Adventure!

Where should our characters go on their next adventure?

Draw your own magical world below!

My adventure is called:
```

Book Builder automatically adds a decorative drawing area and
a writing line. The final paragraph is used as the writing prompt.

## PDF page structure

The generated interior follows a consistent page order:

1. Title page.
2. Copyright page.
3. Illustrated story pages.
4. Optional Meet the Cats page.
5. Optional Draw Your Own Adventure page.

When single-sided illustration printing is selected, a blank
reverse page follows each story and optional backmatter page.

For the three-page example without backmatter, the resulting
PDF contains eight physical pages.

| Physical page | Content        |
| ------------- | -------------- |
| 1             | Title page     |
| 2             | Copyright page |
| 3             | Story page 1   |
| 4             | Blank reverse  |
| 5             | Story page 2   |
| 6             | Blank reverse  |
| 7             | Story page 3   |
| 8             | Blank reverse  |

The expected page count is calculated and checked against the
book metadata before generation.

## Command-line interface

### Arguments and options

| Argument       | Description                                  |
| -------------- | -------------------------------------------- |
| `book_dir`     | Required path to the book project directory  |
| `--fonts-dir`  | Override the shared fonts directory          |
| `--output`     | Override the output PDF path                 |
| `--overwrite`  | Permit replacement of an existing output PDF |
| `--no-color`   | Disable ANSI colour output                   |
| `--version`    | Display the application version              |
| `-h`, `--help` | Display command-line help                    |

By default, the fonts directory is resolved two directory levels
above the book directory, and the output PDF is saved as
`output/interior.pdf` within the book directory.

Explicit relative paths are resolved from the current working
directory.

### Build workflow

The command-line application executes four main stages:

1. Validating the book.
2. Generating the interior.
3. Reporting artwork quality.
4. Validating the generated PDF.

The final PDF is published only after successful post-generation
validation.

### Exit codes

| Code | Meaning                                  |
| ---- | ---------------------------------------- |
| 0    | Successful build, possibly with warnings |
| 1    | Build failure                            |
| 2    | Invalid command-line arguments           |
| 130  | Build interrupted by the user            |

The help and version commands also exit with code 0.

### Build logs

Command output can be redirected to a log file:

```bash
uv run book-builder ../Books/TheEnchantedForest \
    --overwrite > build.log
```

When output is redirected, the application automatically disables
ANSI colour formatting and live progress bar updates.

Periodic progress messages and build reports remain available
in the log.

## Validation and print quality

Book Builder performs validation before and after PDF generation.

### Pre-generation validation

Pre-generation checks include:

- Consistency between metadata and manuscript content.
- Expected page count.
- Supported layout configuration.
- Required copyright content.
- Required illustration and photograph files.
- Required font files.
- ISBN availability.

An unassigned ISBN produces a warning rather than preventing
PDF generation.

### Post-generation validation

Post-generation checks include:

- PDF readability.
- Expected page count.
- Expected page dimensions.
- PDF title and author metadata.
- Blank reverse pages.
- Embedded fonts used by rendered text.
- Raster image presence and effective resolution diagnostics.
- SVG source image elements and unexpected raster artwork on
  SVG illustration pages.

Validation errors prevent publication of the generated PDF.

Warnings identify potential quality or configuration concerns
but do not necessarily prevent publication.

### Artwork quality reporting

The artwork report provides:

- Total artwork placements.
- SVG and raster artwork counts.
- SVG and raster artwork proportions.
- SVG sources containing image elements.
- Raster pixel dimensions.
- Printed artwork dimensions.
- Effective raster resolution.
- Minimum, maximum and mean raster resolution.

Raster artwork below the recommended 300 PPI threshold produces
a warning.

### Atomic PDF publication

PDF generation takes place in a temporary directory on the
destination filesystem.

The temporary PDF is inspected before being published to the
requested output path.

This approach protects an existing output PDF against failures
during generation and validation.

Existing files are not replaced unless the `--overwrite` option
is supplied.

Temporary files are cleaned up when the build completes or
encounters a handled failure.

Atomic publication relies on the destination filesystem
supporting the required filesystem operations.

### Validation limitations

Book Builder provides automated technical checks, not a
comprehensive commercial printing preflight system.

In particular:

- Raster resolution diagnostics are calculated from source image
  dimensions and intended placement.
- SVG inspection does not guarantee that every SVG feature is
  rendered correctly.
- Automated validation does not verify artistic quality,
  readability or the visual completeness of illustrations.
- Successful validation does not guarantee acceptance by
  Amazon KDP or another publishing platform.

Generated PDFs should be visually reviewed and checked against
the publishing platform's current requirements before publication.

## Application architecture

The application uses a modular architecture that separates
content loading, validation, rendering and presentation.

```text
Book project files
        |
        v
Content loading and parsing
        |
        v
Pydantic data models
        |
        v
Pre-generation validation
        |
        v
PDF rendering and artwork diagnostics
        |
        v
Post-generation PDF validation
        |
        v
Atomic PDF publication
```

The command-line interface coordinates these stages and presents
progress, validation results and build summaries.

### Source code structure

```text
src/book_builder/
├── __init__.py
├── artwork_diagnostics.py
├── book.py
├── cli.py
├── geometry.py
├── illustration_paths.py
├── illustration_rendering.py
├── image_processing.py
├── manuscript.py
├── metadata.py
├── models.py
├── output.py
├── page_layouts.py
├── pdf_builder.py
├── pdf_validation.py
├── supporting_content.py
├── terminal.py
├── typography.py
└── validation.py
```

### Module responsibilities

| Module                      | Responsibility                                   |
| --------------------------- | ------------------------------------------------ |
| `models.py`                 | Pydantic models and content consistency          |
| `metadata.py`               | Metadata parsing and conversion                  |
| `manuscript.py`             | Manuscript parsing                               |
| `supporting_content.py`     | Supporting text and metadata substitution        |
| `book.py`                   | Loading complete book projects                   |
| `geometry.py`               | Page dimensions and layout geometry              |
| `illustration_paths.py`     | Illustration path resolution                     |
| `illustration_rendering.py` | SVG and raster rendering                         |
| `image_processing.py`       | Image processing, placement and resolution       |
| `artwork_diagnostics.py`    | Format-specific artwork diagnostics              |
| `typography.py`             | TrueType font registration                       |
| `page_layouts.py`           | Individual page layout and rendering             |
| `pdf_builder.py`            | Interior PDF generation                          |
| `validation.py`             | Pre-generation validation                        |
| `pdf_validation.py`         | Post-generation PDF validation                   |
| `output.py`                 | Temporary files and atomic publication           |
| `terminal.py`               | Terminal presentation and progress reporting     |
| `cli.py`                    | Command-line interface and workflow coordination |

## Development and testing

Install the development dependencies:

```bash
uv sync
```

Format the source code:

```bash
uv run ruff format .
```

Check for linting issues:

```bash
uv run ruff check .
```

Run the automated test suite:

```bash
uv run pytest
```

Run the test suite with coverage reporting:

```bash
uv run pytest --cov=book_builder --cov-report=term-missing
```

Run the end-to-end CLI integration tests:

```bash
uv run pytest tests/test_cli_integration.py -v
```

### Test coverage

At the completion of version 0.1.0, the project achieved:

- 717 passing automated tests.
- 100% measured source code coverage.
- Successful Ruff formatting and linting checks.

The test suite includes:

- Unit tests for parsing and data validation.
- Page geometry and image placement tests.
- Artwork diagnostics tests.
- PDF rendering and inspection tests.
- Filesystem and atomic publication tests.
- Terminal output and progress reporting tests.
- CLI exception handling tests.
- End-to-end integration tests using real PDF generation,
  embedded TrueType fonts and SVG artwork.

Tests use fictional book content and temporary directories
rather than relying on private publishing project assets.

## Current scope and limitations

Version 0.1.0 focuses on illustrated paperback interiors with
the following characteristics:

- No-bleed page layouts.
- Story text above illustrations.
- Single-sided or double-sided illustration printing.
- Custom TrueType typography.
- SVG and PNG artwork.
- Fixed title, copyright, story and optional backmatter layouts.
- No printed page numbers.

The following capabilities are outside the current scope:

- Cover and spine generation.
- EPUB and other electronic book formats.
- Full-bleed layouts.
- Arbitrary page layout templates.
- Automatic illustration generation.
- Direct integration with publishing platforms.

Future development will be guided by practical publishing needs.

## AI-assisted development

Book Builder was developed through an AI-assisted software
development workflow using ChatGPT.

The project requirements, publishing objectives and architectural
decisions were developed collaboratively, with substantial
assistance from AI in implementation, test development,
documentation and debugging.

The author directed the project, integrated the generated code,
reviewed application behaviour, ran automated tests, performed
manual PDF inspections and verified the publishing workflow.

The application itself does not require AI services at runtime.

This project explores how AI-assisted software development can
be used to create practical, reusable tools for independent
publishing while maintaining automated testing, validation and
reliable application behaviour.

## License

Book Builder is licensed under the Apache License, Version 2.0.

See the [LICENSE](LICENSE) file for details.

Book content, illustrations, photographs and external font files
are managed separately and may be subject to their own licensing
and copyright conditions.
