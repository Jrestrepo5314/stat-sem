# Referencia externa de las medias latentes en el análisis multigrupo (lavaan): diferencia de la media de cada
# constructo entre grupos en el modelo de invarianza escalar, con su error típico.
#   - sexo (2 grupos) y área (3 grupos, con la comparación entre los dos grupos que no son el de referencia)
#   - la encuesta alterada de validar_invarianza_parcial.R, con invarianza escalar parcial
#   Rscript validar_medias_latentes.R <encuesta_demo.csv> <salida.csv>
suppressPackageStartupMessages(library(lavaan))
args <- commandArgs(trailingOnly = TRUE)
d <- read.csv(args[1])
medicion <- "
  clima =~ cli1 + cli2 + cli3
  compromiso =~ com1 + com2 + com3
  desempeno =~ des1 + des2 + des3
"
factores <- c("clima", "compromiso", "desempeno")
filas <- list()
poner <- function(caso, factor, comparacion, que, valor) {
  filas[[length(filas) + 1]] <<- data.frame(caso = caso, factor = factor, comparacion = comparacion, que = que, valor = as.numeric(valor))
}
medias <- function(caso, f, G) {
  pe <- parameterEstimates(f)
  V <- vcov(f)
  pt <- parTable(f)
  for (k in factores) {
    for (g in 2:G) {
      fila <- pe[pe$lhs == k & pe$op == "~1" & pe$group == g, ]
      poner(caso, k, paste0(g, "-1"), "dif", fila$est); poner(caso, k, paste0(g, "-1"), "ee", fila$se)
    }
    if (G == 3) {          # grupo 3 menos grupo 2, por el método delta
      i2 <- pt$free[pt$lhs == k & pt$op == "~1" & pt$group == 2]; i3 <- pt$free[pt$lhs == k & pt$op == "~1" & pt$group == 3]
      poner(caso, k, "3-2", "dif", coef(f)[i3] - coef(f)[i2])
      poner(caso, k, "3-2", "ee", sqrt(V[i3, i3] + V[i2, i2] - 2 * V[i2, i3]))
    }
    for (g in 1:G) poner(caso, k, as.character(g), "varianza", pe$est[pe$lhs == k & pe$op == "~~" & pe$rhs == k & pe$group == g])
  }
}
medias("sexo", cfa(medicion, data = d, group = "sexo", group.equal = c("loadings", "intercepts")), 2)
medias("area", cfa(medicion, data = d, group = "area", group.equal = c("loadings", "intercepts")), 3)
h <- d$sexo == 2
d$com2[h] <- 0.35 * d$com2[h] + 0.65 * ((d$id[h] * 7) %% 5 + 1)
d$des1[h] <- d$des1[h] + 0.9
medias("parcial", cfa(medicion, data = d, group = "sexo", group.equal = c("loadings", "intercepts"), group.partial = c("compromiso=~com2", "des1~1")), 2)
write.csv(do.call(rbind, filas), args[2], row.names = FALSE)
cat("listo:", length(filas), "valores\n")
