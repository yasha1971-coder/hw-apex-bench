
bench-explicit:     file format elf64-x86-64


Disassembly of section .init:

Disassembly of section .plt:

Disassembly of section .text:

000000000040bc90 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)>:
  40bc90:	f3 0f 1e fa          	endbr64
  40bc94:	41 57                	push   r15
  40bc96:	89 d1                	mov    ecx,edx
  40bc98:	41 56                	push   r14
  40bc9a:	41 55                	push   r13
  40bc9c:	41 54                	push   r12
  40bc9e:	55                   	push   rbp
  40bc9f:	53                   	push   rbx
  40bca0:	48 89 fb             	mov    rbx,rdi
  40bca3:	48 83 ec 08          	sub    rsp,0x8
  40bca7:	48 8b 07             	mov    rax,QWORD PTR [rdi]
  40bcaa:	44 8b 20             	mov    r12d,DWORD PTR [rax]
  40bcad:	48 83 c0 04          	add    rax,0x4
  40bcb1:	48 89 07             	mov    QWORD PTR [rdi],rax
  40bcb4:	41 0f b6 d4          	movzx  edx,r12b
  40bcb8:	89 d0                	mov    eax,edx
  40bcba:	0f b7 04 46          	movzx  eax,WORD PTR [rsi+rax*2]
  40bcbe:	81 fa ff 00 00 00    	cmp    edx,0xff
  40bcc4:	0f 85 9e 00 00 00    	jne    40bd68 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xd8>
  40bcca:	48 8b 77 08          	mov    rsi,QWORD PTR [rdi+0x8]
  40bcce:	48 8b 47 20          	mov    rax,QWORD PTR [rdi+0x20]
  40bcd2:	45 31 c0             	xor    r8d,r8d
  40bcd5:	48 29 f0             	sub    rax,rsi
  40bcd8:	48 83 f8 01          	cmp    rax,0x1
  40bcdc:	7e 71                	jle    40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bcde:	0f b7 06             	movzx  eax,WORD PTR [rsi]
  40bce1:	66 3d ff 1f          	cmp    ax,0x1fff
  40bce5:	77 60                	ja     40bd47 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xb7>
  40bce7:	89 c7                	mov    edi,eax
  40bce9:	89 c2                	mov    edx,eax
  40bceb:	66 c1 ef 04          	shr    di,0x4
  40bcef:	83 e2 0f             	and    edx,0xf
  40bcf2:	66 83 e7 7f          	and    di,0x7f
  40bcf6:	75 40                	jne    40bd38 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xa8>
  40bcf8:	66 c1 e8 0b          	shr    ax,0xb
  40bcfc:	0f 85 ce 01 00 00    	jne    40bed0 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x240>
  40bd02:	45 31 c0             	xor    r8d,r8d
  40bd05:	31 ff                	xor    edi,edi
  40bd07:	66 85 d2             	test   dx,dx
  40bd0a:	0f 84 c0 01 00 00    	je     40bed0 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x240>
  40bd10:	89 d0                	mov    eax,edx
  40bd12:	c1 e7 04             	shl    edi,0x4
  40bd15:	48 83 c6 02          	add    rsi,0x2
  40bd19:	09 f8                	or     eax,edi
  40bd1b:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40bd1f:	44 09 c0             	or     eax,r8d
  40bd22:	89 c5                	mov    ebp,eax
  40bd24:	83 e0 0f             	and    eax,0xf
  40bd27:	c1 ed 04             	shr    ebp,0x4
  40bd2a:	83 e5 7f             	and    ebp,0x7f
  40bd2d:	89 ea                	mov    edx,ebp
  40bd2f:	09 c2                	or     edx,eax
  40bd31:	eb 44                	jmp    40bd77 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xe7>
  40bd33:	0f 1f 44 00 00       	nop    DWORD PTR [rax+rax*1+0x0]
  40bd38:	0f b7 ff             	movzx  edi,di
  40bd3b:	8d 47 fc             	lea    eax,[rdi-0x4]
  40bd3e:	83 f8 3c             	cmp    eax,0x3c
  40bd41:	0f 86 99 01 00 00    	jbe    40bee0 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x250>
  40bd47:	48 83 c6 02          	add    rsi,0x2
  40bd4b:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40bd4f:	48 83 c4 08          	add    rsp,0x8
  40bd53:	44 89 c0             	mov    eax,r8d
  40bd56:	5b                   	pop    rbx
  40bd57:	5d                   	pop    rbp
  40bd58:	41 5c                	pop    r12
  40bd5a:	41 5d                	pop    r13
  40bd5c:	41 5e                	pop    r14
  40bd5e:	41 5f                	pop    r15
  40bd60:	c3                   	ret
  40bd61:	0f 1f 80 00 00 00 00 	nop    DWORD PTR [rax+0x0]
  40bd68:	89 c5                	mov    ebp,eax
  40bd6a:	83 e0 0f             	and    eax,0xf
  40bd6d:	c1 ed 04             	shr    ebp,0x4
  40bd70:	83 e5 7f             	and    ebp,0x7f
  40bd73:	89 ea                	mov    edx,ebp
  40bd75:	09 c2                	or     edx,eax
  40bd77:	85 d2                	test   edx,edx
  40bd79:	0f 84 b4 01 00 00    	je     40bf33 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x2a3>
  40bd7f:	4c 8b 4b 10          	mov    r9,QWORD PTR [rbx+0x10]
  40bd83:	48 8b 73 28          	mov    rsi,QWORD PTR [rbx+0x28]
  40bd87:	89 c2                	mov    edx,eax
  40bd89:	45 31 c0             	xor    r8d,r8d
  40bd8c:	4c 29 ce             	sub    rsi,r9
  40bd8f:	48 39 d6             	cmp    rsi,rdx
  40bd92:	7c bb                	jl     40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bd94:	48 8b 7b 18          	mov    rdi,QWORD PTR [rbx+0x18]
  40bd98:	48 8b 73 38          	mov    rsi,QWORD PTR [rbx+0x38]
  40bd9c:	01 e8                	add    eax,ebp
  40bd9e:	89 c0                	mov    eax,eax
  40bda0:	48 29 fe             	sub    rsi,rdi
  40bda3:	48 39 c6             	cmp    rsi,rax
  40bda6:	7c a7                	jl     40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bda8:	48 8b 73 30          	mov    rsi,QWORD PTR [rbx+0x30]
  40bdac:	85 ed                	test   ebp,ebp
  40bdae:	0f 84 c4 00 00 00    	je     40be78 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x1e8>
  40bdb4:	41 c1 ec 08          	shr    r12d,0x8
  40bdb8:	41 83 c4 20          	add    r12d,0x20
  40bdbc:	41 39 cc             	cmp    r12d,ecx
  40bdbf:	77 8e                	ja     40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bdc1:	48 89 f8             	mov    rax,rdi
  40bdc4:	45 89 e6             	mov    r14d,r12d
  40bdc7:	48 29 f0             	sub    rax,rsi
  40bdca:	48 01 d0             	add    rax,rdx
  40bdcd:	49 39 c6             	cmp    r14,rax
  40bdd0:	0f 8f 79 ff ff ff    	jg     40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bdd6:	83 fa 08             	cmp    edx,0x8
  40bdd9:	73 6d                	jae    40be48 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x1b8>
  40bddb:	f6 c2 04             	test   dl,0x4
  40bdde:	0f 85 3c 01 00 00    	jne    40bf20 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x290>
  40bde4:	85 d2                	test   edx,edx
  40bde6:	0f 85 c4 00 00 00    	jne    40beb0 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x220>
  40bdec:	c4 e1 f9 6e ca       	vmovq  xmm1,rdx
  40bdf1:	49 f7 de             	neg    r14
  40bdf4:	c5 f1 6c c1          	vpunpcklqdq xmm0,xmm1,xmm1
  40bdf8:	c5 f9 d4 43 10       	vpaddq xmm0,xmm0,XMMWORD PTR [rbx+0x10]
  40bdfd:	c4 e3 f9 16 c7 01    	vpextrq rdi,xmm0,0x1
  40be03:	c5 fa 7f 43 10       	vmovdqu XMMWORD PTR [rbx+0x10],xmm0
  40be08:	0f 1f 84 00 00 00 00 	nop    DWORD PTR [rax+rax*1+0x0]
  40be0f:	00
  40be10:	44 39 e5             	cmp    ebp,r12d
  40be13:	45 89 e5             	mov    r13d,r12d
  40be16:	4a 8d 34 37          	lea    rsi,[rdi+r14*1]
  40be1a:	44 0f 46 ed          	cmovbe r13d,ebp
  40be1e:	45 89 ef             	mov    r15d,r13d
  40be21:	4c 89 fa             	mov    rdx,r15
  40be24:	e8 47 52 ff ff       	call   401070 <_init+0x70>
  40be29:	48 8b 7b 18          	mov    rdi,QWORD PTR [rbx+0x18]
  40be2d:	4c 01 ff             	add    rdi,r15
  40be30:	48 89 7b 18          	mov    QWORD PTR [rbx+0x18],rdi
  40be34:	44 29 ed             	sub    ebp,r13d
  40be37:	75 d7                	jne    40be10 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x180>
  40be39:	41 b8 01 00 00 00    	mov    r8d,0x1
  40be3f:	e9 0b ff ff ff       	jmp    40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40be44:	0f 1f 40 00          	nop    DWORD PTR [rax+0x0]
  40be48:	49 8b 44 11 f8       	mov    rax,QWORD PTR [r9+rdx*1-0x8]
  40be4d:	8d 72 ff             	lea    esi,[rdx-0x1]
  40be50:	48 89 44 17 f8       	mov    QWORD PTR [rdi+rdx*1-0x8],rax
  40be55:	83 fe 08             	cmp    esi,0x8
  40be58:	72 92                	jb     40bdec <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x15c>
  40be5a:	83 e6 f8             	and    esi,0xfffffff8
  40be5d:	31 c0                	xor    eax,eax
  40be5f:	89 c1                	mov    ecx,eax
  40be61:	83 c0 08             	add    eax,0x8
  40be64:	4d 8b 04 09          	mov    r8,QWORD PTR [r9+rcx*1]
  40be68:	4c 89 04 0f          	mov    QWORD PTR [rdi+rcx*1],r8
  40be6c:	39 f0                	cmp    eax,esi
  40be6e:	72 ef                	jb     40be5f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x1cf>
  40be70:	e9 77 ff ff ff       	jmp    40bdec <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x15c>
  40be75:	0f 1f 00             	nop    DWORD PTR [rax]
  40be78:	83 fa 08             	cmp    edx,0x8
  40be7b:	73 76                	jae    40bef3 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x263>
  40be7d:	f6 c2 04             	test   dl,0x4
  40be80:	0f 85 b5 00 00 00    	jne    40bf3b <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x2ab>
  40be86:	85 d2                	test   edx,edx
  40be88:	74 0f                	je     40be99 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x209>
  40be8a:	41 0f b6 01          	movzx  eax,BYTE PTR [r9]
  40be8e:	88 07                	mov    BYTE PTR [rdi],al
  40be90:	f6 c2 02             	test   dl,0x2
  40be93:	0f 85 b5 00 00 00    	jne    40bf4e <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x2be>
  40be99:	c4 e1 f9 6e d2       	vmovq  xmm2,rdx
  40be9e:	c5 e9 6c c2          	vpunpcklqdq xmm0,xmm2,xmm2
  40bea2:	c5 f9 d4 43 10       	vpaddq xmm0,xmm0,XMMWORD PTR [rbx+0x10]
  40bea7:	c5 fa 7f 43 10       	vmovdqu XMMWORD PTR [rbx+0x10],xmm0
  40beac:	eb 8b                	jmp    40be39 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x1a9>
  40beae:	66 90                	xchg   ax,ax
  40beb0:	41 0f b6 01          	movzx  eax,BYTE PTR [r9]
  40beb4:	88 07                	mov    BYTE PTR [rdi],al
  40beb6:	f6 c2 02             	test   dl,0x2
  40beb9:	0f 84 2d ff ff ff    	je     40bdec <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x15c>
  40bebf:	41 0f b7 44 11 fe    	movzx  eax,WORD PTR [r9+rdx*1-0x2]
  40bec5:	66 89 44 17 fe       	mov    WORD PTR [rdi+rdx*1-0x2],ax
  40beca:	e9 1d ff ff ff       	jmp    40bdec <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x15c>
  40becf:	90                   	nop
  40bed0:	48 83 c6 02          	add    rsi,0x2
  40bed4:	45 31 c0             	xor    r8d,r8d
  40bed7:	48 89 73 08          	mov    QWORD PTR [rbx+0x8],rsi
  40bedb:	e9 6f fe ff ff       	jmp    40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bee0:	45 31 c0             	xor    r8d,r8d
  40bee3:	83 f8 1c             	cmp    eax,0x1c
  40bee6:	41 0f 96 c0          	setbe  r8b
  40beea:	41 c1 e0 0f          	shl    r8d,0xf
  40beee:	e9 1d fe ff ff       	jmp    40bd10 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x80>
  40bef3:	49 8b 44 11 f8       	mov    rax,QWORD PTR [r9+rdx*1-0x8]
  40bef8:	8d 72 ff             	lea    esi,[rdx-0x1]
  40befb:	48 89 44 17 f8       	mov    QWORD PTR [rdi+rdx*1-0x8],rax
  40bf00:	83 fe 08             	cmp    esi,0x8
  40bf03:	72 94                	jb     40be99 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x209>
  40bf05:	83 e6 f8             	and    esi,0xfffffff8
  40bf08:	31 c0                	xor    eax,eax
  40bf0a:	89 c1                	mov    ecx,eax
  40bf0c:	83 c0 08             	add    eax,0x8
  40bf0f:	4d 8b 04 09          	mov    r8,QWORD PTR [r9+rcx*1]
  40bf13:	4c 89 04 0f          	mov    QWORD PTR [rdi+rcx*1],r8
  40bf17:	39 f0                	cmp    eax,esi
  40bf19:	72 ef                	jb     40bf0a <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x27a>
  40bf1b:	e9 79 ff ff ff       	jmp    40be99 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x209>
  40bf20:	41 8b 01             	mov    eax,DWORD PTR [r9]
  40bf23:	89 07                	mov    DWORD PTR [rdi],eax
  40bf25:	41 8b 44 11 fc       	mov    eax,DWORD PTR [r9+rdx*1-0x4]
  40bf2a:	89 44 17 fc          	mov    DWORD PTR [rdi+rdx*1-0x4],eax
  40bf2e:	e9 b9 fe ff ff       	jmp    40bdec <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x15c>
  40bf33:	45 31 c0             	xor    r8d,r8d
  40bf36:	e9 14 fe ff ff       	jmp    40bd4f <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0xbf>
  40bf3b:	41 8b 01             	mov    eax,DWORD PTR [r9]
  40bf3e:	89 07                	mov    DWORD PTR [rdi],eax
  40bf40:	41 8b 44 11 fc       	mov    eax,DWORD PTR [r9+rdx*1-0x4]
  40bf45:	89 44 17 fc          	mov    DWORD PTR [rdi+rdx*1-0x4],eax
  40bf49:	e9 4b ff ff ff       	jmp    40be99 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x209>
  40bf4e:	41 0f b7 44 11 fe    	movzx  eax,WORD PTR [r9+rdx*1-0x2]
  40bf54:	66 89 44 17 fe       	mov    WORD PTR [rdi+rdx*1-0x2],ax
  40bf59:	e9 3b ff ff ff       	jmp    40be99 <dense4::explicit_checked(dense4::ExplicitBlock&, unsigned short const*, unsigned int)+0x209>

Disassembly of section __libc_freeres_fn:

Disassembly of section .fini:
