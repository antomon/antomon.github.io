// Pubblicazione automatica del libro NIS2.
// Compatibile con Windows, macOS e Linux.

// Esegue la pubblicazione solo dopo una generazione integrale.
if (Deno.env.get("QUARTO_PROJECT_RENDER_ALL") !== "1") {
  Deno.exit(0);
}

const source = "_book";
const destination = "../docs/libro-nis2";

async function copyDirectory(src: string, dst: string) {
  await Deno.mkdir(dst, { recursive: true });

  for await (const entry of Deno.readDir(src)) {
    const srcPath = `${src}/${entry.name}`;
    const dstPath = `${dst}/${entry.name}`;

    if (entry.isDirectory) {
      await copyDirectory(srcPath, dstPath);
    } else if (entry.isFile) {
      await Deno.copyFile(srcPath, dstPath);
    }
  }
}

// Verifica che il libro sia stato generato.
const index = await Deno.stat(`${source}/index.html`);

if (!index.isFile) {
  throw new Error("Output del libro non valido.");
}

// Elimina esclusivamente la precedente pubblicazione del libro.
try {
  await Deno.remove(destination, { recursive: true });
} catch (error) {
  if (!(error instanceof Deno.errors.NotFound)) {
    throw error;
  }
}

// Copia la nuova versione.
await copyDirectory(source, destination);

console.log("Libro NIS2 pubblicato in docs/libro-nis2/");