# latexmk: PDF con pdflatex y bibtex. Los archivos auxiliares van a build/ y el PDF
# queda aquí, en docs/informe/informe.pdf.
$pdf_mode = 1;
$aux_dir = 'build';
$out_dir = '.';
@default_files = ('informe.tex');
