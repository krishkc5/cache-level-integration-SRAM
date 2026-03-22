`timescale 1ns / 1ps

module sram16x4_model #(
    parameter integer ADDR_W = sram_config_pkg::ADDR_WIDTH,
    parameter integer DATA_W = sram_config_pkg::DATA_WIDTH,
    parameter integer NUM_WORDS = sram_config_pkg::SRAM_NUM_WORDS,
    parameter integer READ_LATENCY = sram_config_pkg::READ_LATENCY_CYCLES,
    parameter integer WRITE_LATENCY = sram_config_pkg::WRITE_LATENCY_CYCLES,
    parameter integer E_READ_PER_WORD_AJ = sram_config_pkg::E_READ_PER_WORD_AJ,
    parameter integer E_WRITE_PER_WORD_AJ = sram_config_pkg::E_WRITE_PER_WORD_AJ,
    parameter integer E_WRITE_FULL_ARRAY_AJ = sram_config_pkg::E_WRITE_FULL_ARRAY_AJ,
    parameter integer LEAKAGE_ENERGY_PER_CYCLE_AJ = sram_config_pkg::LEAKAGE_ENERGY_PER_CYCLE_AJ,
    parameter integer WRITE_ENERGY_MODE_IS_PER_WORD = sram_config_pkg::WRITE_ENERGY_MODE_IS_PER_WORD
) (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 req_valid,
    input  wire                 req_write,
    input  wire [ADDR_W-1:0]    addr,
    input  wire [DATA_W-1:0]    wdata,
    output wire                 ready,
    output wire                 busy,
    output reg                  resp_valid,
    output reg  [DATA_W-1:0]    rdata,
    output reg  [31:0]          read_count,
    output reg  [31:0]          write_count,
    output reg  [31:0]          idle_cycle_count,
    output reg  [63:0]          dynamic_read_energy_aj,
    output reg  [63:0]          dynamic_write_energy_aj,
    output reg  [63:0]          leakage_energy_aj,
    output wire [63:0]          total_energy_aj
);

  // Cadence metrics enter this model through the generated config package:
  // - READ_LATENCY / WRITE_LATENCY come from the measured timing anchors
  // - energy increments come from measured write power plus placeholder logic
  reg [DATA_W-1:0] mem_array [0:NUM_WORDS-1];
  reg              pending_valid;
  reg              pending_write;
  reg [ADDR_W-1:0] pending_addr;
  reg [DATA_W-1:0] pending_wdata;
  integer          cycles_remaining;
  integer          word_idx;

  assign ready = !pending_valid;
  assign busy = pending_valid;
  assign total_energy_aj = dynamic_read_energy_aj + dynamic_write_energy_aj + leakage_energy_aj;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      resp_valid <= 1'b0;
      rdata <= {DATA_W{1'b0}};
      pending_valid <= 1'b0;
      pending_write <= 1'b0;
      pending_addr <= {ADDR_W{1'b0}};
      pending_wdata <= {DATA_W{1'b0}};
      cycles_remaining <= 0;
      read_count <= 32'd0;
      write_count <= 32'd0;
      idle_cycle_count <= 32'd0;
      dynamic_read_energy_aj <= 64'd0;
      dynamic_write_energy_aj <= 64'd0;
      leakage_energy_aj <= 64'd0;
      for (word_idx = 0; word_idx < NUM_WORDS; word_idx = word_idx + 1) begin
        mem_array[word_idx] <= {DATA_W{1'b0}};
      end
    end else begin
      resp_valid <= 1'b0;

      if (pending_valid) begin
        if (cycles_remaining > 1) begin
          cycles_remaining <= cycles_remaining - 1;
        end else begin
          pending_valid <= 1'b0;
          cycles_remaining <= 0;
          resp_valid <= 1'b1;

          if (pending_write) begin
            mem_array[pending_addr] <= pending_wdata;
            write_count <= write_count + 1'b1;
            if (WRITE_ENERGY_MODE_IS_PER_WORD != 0) begin
              dynamic_write_energy_aj <= dynamic_write_energy_aj + E_WRITE_PER_WORD_AJ;
            end else begin
              dynamic_write_energy_aj <= dynamic_write_energy_aj + E_WRITE_FULL_ARRAY_AJ;
            end
          end else begin
            rdata <= mem_array[pending_addr];
            read_count <= read_count + 1'b1;
            dynamic_read_energy_aj <= dynamic_read_energy_aj + E_READ_PER_WORD_AJ;
          end
        end
      end else if (req_valid) begin
        pending_valid <= 1'b1;
        pending_write <= req_write;
        pending_addr <= addr;
        pending_wdata <= wdata;
        cycles_remaining <= req_write ? WRITE_LATENCY : READ_LATENCY;
      end else begin
        idle_cycle_count <= idle_cycle_count + 1'b1;
        leakage_energy_aj <= leakage_energy_aj + LEAKAGE_ENERGY_PER_CYCLE_AJ;
      end
    end
  end

endmodule
