import { createHmac } from "node:crypto";

// Codes de double authentification (RFC 6238, SHA-1, 6 chiffres, 30 s) calculés sans dépendance de plus.
const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";

export function base32(octets: Uint8Array): string {
  let bits = "";
  for (const o of octets) bits += o.toString(2).padStart(8, "0");
  let sortie = "";
  for (let i = 0; i + 5 <= bits.length; i += 5)
    sortie += ALPHABET[parseInt(bits.slice(i, i + 5), 2)];
  return sortie;
}

function decoder(secret: string): Buffer {
  let bits = "";
  for (const c of secret.replace(/=+$/, "").toUpperCase()) {
    const valeur = ALPHABET.indexOf(c);
    if (valeur < 0) throw new Error("Secret TOTP invalide.");
    bits += valeur.toString(2).padStart(5, "0");
  }
  const octets: number[] = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) octets.push(parseInt(bits.slice(i, i + 8), 2));
  return Buffer.from(octets);
}

export function codeTotp(secret: string, instant = Date.now()): string {
  const compteur = Buffer.alloc(8);
  compteur.writeBigUInt64BE(BigInt(Math.floor(instant / 30_000)));
  const empreinte = createHmac("sha1", decoder(secret)).update(compteur).digest();
  const decalage = (empreinte[empreinte.length - 1] ?? 0) & 0xf;
  const valeur = (empreinte.readUInt32BE(decalage) & 0x7fffffff) % 1_000_000;
  return String(valeur).padStart(6, "0");
}
