# Referencia externa de la invarianza parcial (lavaan, group.partial). La encuesta de demostración es invariante, así
# que se altera a propósito en el grupo 2 (hombres): com2 pierde relación con su constructo y des1 sube 0.9 puntos.
# La misma alteración está en tests/test_multigrupo.py.
#   Rscript validar_invarianza_parcial.R <encuesta_demo.csv> <salida.csv>
suppressPackageStartupMessages(library(lavaan))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
h <- d$sexo == 2
d$com2[h] <- 0.35 * d$com2[h] + 0.65 * ((d$id[h] * 7) %% 5 + 1)
d$des1[h] <- d$des1[h] + 0.9
medicion <- "
  clima =~ cli1 + cli2 + cli3
  compromiso =~ com1 + com2 + com3
  desempeno =~ des1 + des2 + des3
"
filas <- list()
poner <- function(modelo, que, valor) filas[[length(filas) + 1]] <<- data.frame(modelo = modelo, que = que, valor = as.numeric(valor))
modelos <- list(
  configural = list(igual = "", libre = ""),
  metrica = list(igual = "loadings", libre = ""),
  metrica_parcial = list(igual = "loadings", libre = "compromiso=~com2"),
  escalar_previa = list(igual = c("loadings", "intercepts"), libre = "compromiso=~com2"),
  escalar_parcial = list(igual = c("loadings", "intercepts"), libre = c("compromiso=~com2", "des1~1")),
  estricta_previa = list(igual = c("loadings", "intercepts", "residuals"), libre = c("compromiso=~com2", "des1~1"))
)
ajustes <- list()
for (n in names(modelos)) {
  f <- cfa(medicion, data = d, group = "sexo", group.equal = modelos[[n]]$igual, group.partial = modelos[[n]]$libre)
  ajustes[[n]] <- f
  m <- fitMeasures(f, c("chisq", "df", "cfi", "rmsea", "npar"))
  for (k in names(m)) poner(n, k, m[[k]])
}
# valores del parámetro liberado en cada grupo
pe <- parameterEstimates(ajustes$escalar_parcial)
for (g in 1:2) {
  poner("escalar_parcial", paste0("carga_com2_g", g), pe$est[pe$lhs == "compromiso" & pe$op == "=~" & pe$rhs == "com2" & pe$group == g])
  poner("escalar_parcial", paste0("intercepto_des1_g", g), pe$est[pe$lhs == "des1" & pe$op == "~1" & pe$group == g])
}
# ¿a qué parámetro apunta lavaan? Prueba de puntuación de cada igualdad en el modelo métrico y en el escalar previo
apunta <- function(f, op) {
  s <- lavTestScore(f)$uni
  pt <- parTable(f)
  s$lhs_nombre <- sapply(s$lhs, function(p) { fila <- pt[pt$plabel == p, ]; paste(fila$lhs, fila$op, fila$rhs) })
  s$op_par <- sapply(s$lhs, function(p) pt$op[pt$plabel == p])
  s <- s[s$op_par == op, ]
  s[which.max(s$X2), ]
}
a <- apunta(ajustes$metrica, "=~"); cat("métrica: lavaan apunta a", a$lhs_nombre, "X2 =", a$X2, "\n")
b <- apunta(ajustes$escalar_previa, "~1"); cat("escalar: lavaan apunta a", b$lhs_nombre, "X2 =", b$X2, "\n")
poner("apunta_metrica", a$lhs_nombre, a$X2); poner("apunta_escalar", b$lhs_nombre, b$X2)
write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
